"""Standalone CDF of blame-derived supported scenario residence, in days."""
import argparse
from collections import Counter
import csv
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_INPUT = HERE.parent / "data/categorization.csv"
DEFAULT_OUTPUT = HERE / "figures/blame_time_cdf.png"
OUTPUT_DPI = 900


def load_data(path):
    values, missing = [], 0
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if "time in codebase (days)" not in (reader.fieldnames or []):
            raise ValueError("Input needs a time in codebase (days) column.")
        for row in reader:
            if not row["time in codebase (days)"].strip():
                missing += 1
                continue
            value = float(row["time in codebase (days)"])
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"Invalid residence: {row['time in codebase (days)']!r}")
            values.append(value)
    if not values:
        raise ValueError("No available residence measurements.")
    return values, missing


def ecdf(values):
    counts = Counter(values)
    cumulative, points = 0, []
    for value in sorted(counts):
        cumulative += counts[value]
        points.append((value, cumulative / len(values)))
    return points


def plot(input_path, output_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter, ScalarFormatter

    values, missing = load_data(input_path)
    points = ecdf(values)
    with plt.rc_context({"svg.fonttype": "none", "font.size": 9,
                         "axes.spines.top": False, "axes.spines.right": False}):
        fig, ax = plt.subplots(figsize=(8.6, 4.6), layout="constrained")
        ax.step([0, *[x for x, _ in points], max(1, max(values)) * 1.3],
                [0, *[y for _, y in points], 1], where="post",
                color="#333333", linewidth=1.5)
        ax.set_xscale("symlog", linthresh=1)
        ax.set_xticks([0, 1, 7, 30, 100, 365, 1000, 4000])
        ax.xaxis.set_major_formatter(ScalarFormatter())
        ax.set_xlim(-.1, max(1, max(values)) * 1.3)
        ax.set_ylim(0, 1.02)
        ax.set_yticks([0, .25, .5, .75, 1])
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.set_xlabel("Time in Codebase (days, log scale)")
        ax.set_ylabel("CDF")
        # ax.text(.98, .05, f"n={len(values)}",
        #         transform=ax.transAxes, ha="right", va="bottom")
        ax.grid(axis="y", color="#e9e9e9", linewidth=.6)
        ax.set_axisbelow(True)
        output_path = Path(output_path)
        if output_path.resolve() == Path(input_path).resolve():
            raise ValueError("Output must not overwrite input.")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=OUTPUT_DPI, facecolor="white",
                    metadata={"Title": "Blame-derived residence empirical CDF"})
        plt.close(fig)
    return len(values), missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    n, missing = plot(args.input, args.output)
    print(f"Wrote {args.output}: n={n}; missing={missing}.")


if __name__ == "__main__":
    main()
