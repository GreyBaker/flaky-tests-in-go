"""Preview or run verified groups, retaining raw output without summarizing it."""
import argparse
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
VERIFIED_TESTS = Path("reproduction/verified_tests.txt")
OUTCOMES = ROOT / "outcomes"
TEST_SECONDS = 30 * 60
SETUP_SECONDS = 3600
BETWEEN_GROUP_SECONDS = 5
RUN_CEILING = sys.maxsize
SCHEDULED_CUTOFF_EXIT = 124
INTERRUPTED_EXIT = 130
WINDOWS_INTERRUPT_EXIT = 0xC000013A
PHASE_ENV = "REPRODUCTION_PHASE_FILE"
SECONDS_ENV = "REPRODUCTION_TEST_SECONDS"
ANSI = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")
FAILURE = re.compile(
    rb"^\s*(?:--- FAIL:|FAIL(?:\s|$)|panic:|fatal error:|WARNING: DATA RACE|"
    rb"Setup/runner error:|Cleanup needs attention:)|"
    rb"^\s*(?:Test Files|Tests)\s+.*\b[1-9]\d*\s+failed\b", re.MULTILINE)


def load_queue(root=ROOT):
    root = Path(root).resolve()
    snapshot = (root / VERIFIED_TESTS).read_bytes()
    jobs = []
    seen = set()
    for number, entry in enumerate(snapshot.decode("utf-8-sig").splitlines(), 1):
        if not entry.strip():
            continue
        relative = Path(entry)
        if relative.is_absolute() or PureWindowsPath(entry).anchor or relative.name != "run.py":
            raise ValueError(f"{VERIFIED_TESTS}:{number}: expected a relative run.py path: {entry}")
        runner = (root / relative).resolve()
        if not runner.is_relative_to(root):
            raise ValueError(f"{VERIFIED_TESTS}:{number}: runner escapes the bundle: {entry}")
        if runner in seen:
            raise ValueError(f"{VERIFIED_TESTS}:{number}: duplicate runner: {entry}")
        if not runner.is_file():
            raise ValueError(f"{VERIFIED_TESTS}:{number}: missing runner: {entry}")
        seen.add(runner)
        jobs.append({"name": relative.parent.as_posix(), "runner": runner})
    if not jobs:
        raise ValueError("No verified groups found.")
    return snapshot, jobs


def failure_line(line):
    plain = ANSI.sub(b"", line).replace(b"\r", b"\n")
    if FAILURE.search(plain):
        return True
    if any(int(code) != 0 for code in re.findall(rb"^Process exit:\s*(-?\d+)\s*$", plain, re.MULTILINE)):
        return True
    return plain.lstrip().startswith(("× ".encode(), "✗ ".encode(), "✘ ".encode()))


def phase_complete(path, started, ended):
    try:
        phase = json.loads(path.read_text(encoding="utf-8"))
        test_started = phase["test_started_monotonic"]
        return (phase["test_seconds"] == TEST_SECONDS and started <= test_started <= ended
                and ended - test_started >= TEST_SECONDS)
    except (OSError, ValueError, KeyError, TypeError):
        return False


def request_stop(process):
    if process.poll() is None:
        try:
            process.send_signal(signal.CTRL_BREAK_EVENT if os.name == "nt" else signal.SIGINT)
        except ProcessLookupError:
            pass


def run_group(job, number, output, failures, root=ROOT):
    log_path = output / f"group-{number:02d}.log"
    phase_path = output / f"group-{number:02d}-phase.json"
    copied = False
    process = None
    code = None
    print(f"{number}: {job['name']} -> {log_path}", flush=True)
    with log_path.open("xb") as log:
        def record_failure():
            nonlocal copied
            if not copied:
                log.flush()
                failures.write(f"\n--- {job['name']} [{log_path.name}] ---\n".encode("utf-8"))
                with log_path.open("rb") as source:
                    shutil.copyfileobj(source, failures)
                failures.flush()
                copied = True

        def write(data):
            log.write(data)
            log.flush()
            if copied:
                failures.write(data)
                failures.flush()

        write((job["name"] + "\n").encode("utf-8"))
        started = time.monotonic()
        if "error" in job:
            write(f"Launcher error: {job['error']}\n".encode("utf-8"))
        else:
            argv = [sys.executable, "-u", str(job["runner"]),
                    "--runs", str(RUN_CEILING), "--seconds", str(SETUP_SECONDS)]
            environment = dict(os.environ, **{
                PHASE_ENV: str(phase_path.resolve()), SECONDS_ENV: str(TEST_SECONDS),
                "PYTHONIOENCODING": "utf-8",
            })
            write(("Command: " + subprocess.list2cmdline(argv) + "\n").encode("utf-8"))
            process_group = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
                             if os.name == "nt" else {"start_new_session": True})
            try:
                process = subprocess.Popen(argv, cwd=root, env=environment,
                                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **process_group)
            except OSError as error:
                write(f"Launcher error: {error}\n".encode("utf-8"))
            if process is not None:
                try:
                    for line in process.stdout:
                        write(line)
                        if failure_line(line):
                            record_failure()
                    code = process.wait()
                except KeyboardInterrupt:
                    request_stop(process)
                    for line in process.stdout:
                        write(line)
                    process.wait()
                    write(b"Launcher interrupted; remaining groups will not start.\n")
                    record_failure()
                    raise
                except BaseException:
                    request_stop(process)
                    for _ in process.stdout:
                        pass
                    process.wait()
                    raise
                finally:
                    process.stdout.close()
        ended = time.monotonic()
        write(f"Runner exit: {code}\n".encode("utf-8"))
        if code in [INTERRUPTED_EXIT, WINDOWS_INTERRUPT_EXIT, WINDOWS_INTERRUPT_EXIT - (1 << 32),
                    -signal.SIGINT, -signal.SIGTERM]:
            write(b"Verification interrupted; remaining groups will not start.\n")
            record_failure()
            raise KeyboardInterrupt()
        if code not in [0, SCHEDULED_CUTOFF_EXIT] or not phase_complete(phase_path, started, ended):
            write(b"Verification did not complete its scheduled test phase; inspect this raw log.\n")
            record_failure()
    return copied


def execute(snapshot, jobs, output, root=ROOT):
    output.mkdir(parents=True, exist_ok=False)
    (output / VERIFIED_TESTS.name).write_bytes(snapshot)
    failed = False
    with (output / "failures.log").open("xb") as failures:
        for number, job in enumerate(jobs, 1):
            failed |= run_group(job, number, output, failures, root)
            if number < len(jobs):
                time.sleep(BETWEEN_GROUP_SECONDS)
    print(f"Finished queue. Raw logs: {output}", flush=True)
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--output", type=Path, default=OUTCOMES)
    args = parser.parse_args()
    try:
        snapshot, jobs = load_queue()
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if not args.execute:
        print("DRY RUN ONLY — no verifications started and no outcomes written.")
        print(f"{len(jobs)} groups; {TEST_SECONDS // 60} test minutes each, excluding setup.")
        for number, job in enumerate(jobs, 1):
            print(f"{number}: {job['name']}")
        print(f"Future logs: {args.output.resolve()}")
        return 0
    return execute(snapshot, jobs, args.output.resolve())


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(INTERRUPTED_EXIT)
