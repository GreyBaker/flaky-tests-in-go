# Reproduction

Scripts share `_runner.py`.

Active coverage is 66 categorized records: 71 case `run.py` files and 13
Dockerfiles. Both grouped Syncthing records retain their separate runners;
the Hugo Unicode-path runner selects the whole parent test, including both
recorded children. Platform- and service-gated attempts remain included.

The Syncthing receive-only and Caddy email cases use case-scoped writable
container working trees owned by the unprivileged runtime user. Other cases
retain the default read-only policy. TypeScript content mapping is compiled
in the image-pinned Go Docker image for Windows, then run natively on Windows from
a fresh private export; it does not reuse the incomplete host checkout.
That attempt remains unverified: initialization fails because compile-time
paths originate in Linux. The synctest attempt runs upstream `internal/synctest`;
it does not add `TestReproduction74386`. The etcd nested-transaction attempt
uses the `integration` build tag, not `cluster_proxy`.

```sh
python reproduction/caddy/TestGetEmail/run.py --runs 500 --seconds 3600
```

Exit codes: 0 passed, 1 subject failure, 2 setup error, 124 outer cutoff—not a reproduced timeout.

Requires Python 3.10+, Docker, Git, Go, upstream build tools and the platform specified in their script.
These prerequisites do not change the recorded verification or root-cause categories.

From the bundle root, `python reproduction/verify.py` previews the 22 curated verified groups
listed in `reproduction/verified_tests.txt`, in file order. Each line is a bundle-relative
`run.py` path; spaces, semicolons and `#` are literal path characters.
After execution authorization, `python reproduction/verify.py --execute` runs them sequentially:
30 minutes each after setup, with a five-second pause between groups.
The new `outcomes/` directory holds the input list, raw group logs and `failures.log`.
Failures do not stop the queue; Ctrl+C does. No summaries or CSV updates are produced.
Use `--output NEW_DIRECTORY` to choose another fresh directory.

Image SHA-256 pins (`@sha256:...`) identify Docker images and are intentionally
retained as an exception to the removed artifact-checksum machinery. Downloaded
archives are not independently checked. Builds always consult Docker's native
layer cache; upstream source revisions remain fixed in the case scripts.

Service cases need disposable infrastructure:
- Ollama: a daemon built from the pinned revision at `OLLAMA_HOST`, with `llama3.2:1b`.
- Kubernetes probes: a real cluster selected by `KUBECONFIG`.
- Moby/Memos: a private Unix-socket daemon in `DOCKER_HOST`. Moby also needs matching runtime tools, fixtures and `DOCKER_INTEGRATION_DAEMON_DEST`.
