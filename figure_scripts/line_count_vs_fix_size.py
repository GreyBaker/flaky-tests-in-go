"""Standalone scatter plot of original flaky-area lines versus scoped fix size."""
import argparse
from collections import defaultdict
import csv
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_INPUT = HERE.parent / "data/categorization.csv"
DEFAULT_OUTPUT = HERE / "figures/line_count_vs_fix_size.png"
OUTPUT_DPI = 900
COLORS = {
    "Concurrency": "#D55E00", "Async Wait": "#0072B2", "Network": "#009E73",
    "Time": "#E69F00", "Randomness": "#CC79A7", "Platform Dependency": "#56B4E9",
    "Too Restrictive Range": "#8C564B", "Unordered Collections": "#6B8E23",
    "Resource Leak": "#7F3B57", "Test Suite Timeout": "#332288", "Not Clear": "#777777",
}


def load_data(path):
    groups = defaultdict(list)
    missing = 0
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"root cause", "flaky area line count", "lines changed"} <= set(reader.fieldnames or []):
            raise ValueError("Input needs root cause, flaky area line count and lines changed columns.")
        for row in reader:
            if row['root cause'].strip() == "Not Clear": continue
            pair = []
            for field in ("flaky area line count", "lines changed"):
                value = float(row[field]) if row[field].strip() else None
                if value is not None and (not math.isfinite(value) or value < 0):
                    raise ValueError(f"Invalid {field}: {row[field]!r}")
                pair.append(value)
            if None in pair:
                missing += 1
            else:
                groups[row["root cause"].strip() or "Unclassified"].append(tuple(pair))
    if not groups:
        raise ValueError("No complete line-count/fix-size pairs.")
    return dict(groups), missing


def plot(input_path, output_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import ScalarFormatter

    groups, missing = load_data(input_path)
    pairs = [pair for values in groups.values() for pair in values]
    with plt.rc_context({"svg.fonttype": "none", "font.size": 9,
                         "axes.spines.top": False, "axes.spines.right": False}):
        fig, ax = plt.subplots(figsize=(10.8, 5.9), layout="constrained")
        for cause in sorted(groups, key=lambda c: (-len(groups[c]), c)):
            selected = groups[cause]
            ax.scatter([p[0] for p in selected], [p[1] for p in selected],
                       s=34, color=COLORS.get(cause, "#777777"), alpha=.8,
                       edgecolors="white", linewidths=.35, label=f"{cause} (n={len(selected)})")
        for dimension, axis in enumerate(("x", "y")):
            values = [p[dimension] for p in pairs]
            if min(values) > 0:
                getattr(ax, f"set_{axis}scale")("log")
            else:
                getattr(ax, f"set_{axis}scale")("symlog", linthresh=1)
            ticks = [10, 30, 100, 300, 1000, 3000] if axis == "x" else [1, 3, 10, 30, 100, 300, 1000]
            getattr(ax, f"set_{axis}ticks")(ticks if min(values) > 0 else [0, *ticks])
            getattr(ax, f"{axis}axis").set_major_formatter(ScalarFormatter())
            getattr(ax, f"set_{axis}lim")(min(values) / 1.4 if min(values) > 0 else -.1,
                                         max(1, max(values)) * 1.3)
        ax.set_xlabel("Flaky Area (lines, log scale)")
        ax.set_ylabel("Lines Changed in Fix (log scale)")
        # ax.set_title(f"Line count versus fix size\nn={len(pairs)} complete pairs; {missing} missing",
        #              loc="left", pad=12)
        ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False, fontsize=8)
        ax.grid(color="#eeeeee", linewidth=.5)
        ax.set_axisbelow(True)
        output_path = Path(output_path)
        if output_path.resolve() == Path(input_path).resolve():
            raise ValueError("Output must not overwrite input.")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=OUTPUT_DPI, facecolor="white",
                    metadata={"Title": "Line count versus fix size"})
        plt.close(fig)
    return len(pairs), missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    n, missing = plot(args.input, args.output)
    print(f"Wrote {args.output}: n={n}; missing pairs={missing}.")


if __name__ == "__main__":
    main()
