"""Standalone box plots of scoped fix lines by root cause."""
import argparse
from collections import defaultdict
import csv
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_INPUT = HERE.parent / "data/categorization.csv"
DEFAULT_OUTPUT = HERE / "figures/fix_lines_by_root.png"
OUTPUT_DPI = 900


def load_data(path):
    groups = defaultdict(list)
    missing = defaultdict(int)
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"root cause", "lines changed"} <= set(reader.fieldnames or []):
            raise ValueError("Input needs root cause and lines changed columns.")
        for row in reader:
            cause = row["root cause"].strip() or "Unclassified"
            if cause == "Not Clear": continue
            groups[cause]
            if not row["lines changed"].strip():
                missing[cause] += 1
                continue
            value = float(row["lines changed"])
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"Invalid fix-line count: {row['lines changed']!r}")
            groups[cause].append(value)
    if not any(groups.values()):
        raise ValueError("No available fix-line counts.")
    return dict(groups), dict(missing)


def plot(input_path, output_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import ScalarFormatter

    groups, missing = load_data(input_path)
    causes = sorted(groups, key=lambda c: (-len(groups[c]), c))
    values = [v for samples in groups.values() for v in samples]
    with plt.rc_context({"svg.fonttype": "none", "font.size": 9,
                         "axes.spines.top": False, "axes.spines.right": False}):
        fig, ax = plt.subplots(figsize=(9.6, max(3.2, .38 * len(causes) + 1.7)),
                               layout="constrained")
        positions = [i for i, c in enumerate(causes, 1) if groups[c]]
        ax.boxplot([groups[causes[i - 1]] for i in positions], positions=positions,
                   orientation="horizontal", widths=.55, whis=1.5, showfliers=True,
                   medianprops={"color": "#222222"},
                   flierprops={"marker": "o", "markersize": 3,
                               "markerfacecolor": "none", "markeredgecolor": "#666666"})
        labels = [f"{c}  (n={len(groups[c])})" for c in causes]
        ax.set_yticks(range(1, len(causes) + 1), labels, fontsize=8)
        ax.invert_yaxis()
        if min(values) > 0:
            ax.set_xscale("log")
            scale_note = "log axis"
        else:
            ax.set_xscale("symlog", linthresh=1)
            scale_note = "log beyond 1; zero retained"
        ax.set_xticks([1, 3, 10, 30, 100, 300, 1000] if min(values) > 0
                      else [0, 1, 3, 10, 30, 100, 300, 1000])
        ax.xaxis.set_major_formatter(ScalarFormatter())
        ax.set_xlim(min(values) / 1.5 if min(values) > 0 else -.1, max(1, max(values)) * 1.25)
        ax.set_xlabel(f"Lines Changed in Fix (log scale)")
        # ax.set_title("Fix lines by root cause", loc="left", pad=12)
        ax.grid(axis="x", color="#ededed", linewidth=.6)
        ax.set_axisbelow(True)
        output_path = Path(output_path)
        if output_path.resolve() == Path(input_path).resolve():
            raise ValueError("Output must not overwrite input.")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=OUTPUT_DPI, facecolor="white",
                    metadata={"Title": "Fix lines by root cause"})
        plt.close(fig)
    return sum(map(len, groups.values())), sum(missing.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    n, missing = plot(args.input, args.output)
    print(f"Wrote {args.output}: n={n}; missing={missing}.")


if __name__ == "__main__":
    main()
