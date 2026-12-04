"""Standalone per-target points and Wilson95 error bars, grouped by root cause."""
import argparse
from collections import defaultdict
import csv
import math
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).resolve().parent
DEFAULT_INPUT = HERE.parent / "data/occurrence_by_root_cause.csv"
DEFAULT_OUTPUT = HERE / "figures/occurrence_by_root_cause.png"
OUTPUT_DPI = 900


def wilson95(failures, total):
    if not 0 <= failures <= total or total <= 0:
        raise ValueError("Wilson95 requires 0 <= failures <= total and total > 0.")
    z = NormalDist().inv_cdf(.975)
    center = (failures + z * z / 2) / (total + z * z)
    radius = z * math.sqrt(failures * (total - failures) / total + z * z / 4) / (total + z * z)
    return (0 if failures == 0 else max(0, center - radius),
            1 if failures == total else min(1, center + radius))


def load_data(path):
    groups, unavailable = defaultdict(list), defaultdict(int)
    seen = set()
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"root_cause", "repository", "target", "label", "failures", "total"}
        if not required <= set(reader.fieldnames or []):
            raise ValueError(f"Input needs columns: {', '.join(sorted(required))}.")
        for row in reader:
            identity = (row["repository"], row["target"], row["label"])
            if identity in seen:
                raise ValueError(f"Duplicate target/event series: {identity}")
            seen.add(identity)
            cause = row["root_cause"].strip() or "Unclassified"
            k, n = int(row["failures"]), int(row["total"])
            if not 0 <= k <= n:
                raise ValueError(f"Invalid failure/total counts: {k}/{n}")
            if row.get("confidence", "").strip() and float(row["confidence"]) != .95:
                raise ValueError("Occurrence error bars use Wilson95, not another confidence level.")
            if not n:
                unavailable[cause] += 1
                rate, lower, upper = None, None, None
                if row.get("lower", "").strip() or row.get("upper", "").strip():
                    raise ValueError("A zero-denominator series must not have confidence bounds.")
            else:
                rate = 100 * k / n
                lower, upper = wilson95(k, n)
                for field, expected in (("lower", lower), ("upper", upper)):
                    if row.get(field, "").strip():
                        saved = float(row[field])
                        if not math.isfinite(saved) or abs(saved - expected) > 1e-10:
                            raise ValueError(f"Saved {field} disagrees with Wilson95 for {identity}.")
                lower, upper = 100 * lower, 100 * upper
            groups[cause].append({
                **row, "failures": k, "total": n, "rate_percent": rate,
                "lower_percent": lower, "upper_percent": upper,
            })
    if not any(row["total"] for rows in groups.values() for row in rows):
        raise ValueError("No eligible target/event occurrence rates.")
    return dict(groups), dict(unavailable)


def group_layout(groups):
    """Place headings above their eligible points, with space between groups."""
    eligible = {cause: sum(row["total"] > 0 for row in rows)
                for cause, rows in groups.items()}
    layout, cursor = [], 0
    for cause in sorted(groups, key=lambda c: (-eligible[c], c)):
        rows = sorted((row for row in groups[cause] if row["total"]), key=lambda r: (
            r["rate_percent"], r["repository"], r["target"], r["label"]))
        points = [(cursor + .85 + .8 * index, row) for index, row in enumerate(rows)]
        layout.append((cause, cursor, points))
        cursor += .85 + .8 * max(1, len(rows)) + .7
    return layout, cursor


def plot(input_path, output_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    groups, unavailable = load_data(input_path)
    eligible = {c: sum(row["total"] > 0 for row in rows) for c, rows in groups.items()}
    layout, height = group_layout(groups)
    with plt.rc_context({"svg.fonttype": "none", "font.size": 9,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.spines.left": True}):
        fig, ax = plt.subplots(figsize=(10, max(4.2, .19 * height + .65)),
                               layout="constrained")
        for index, (cause, heading_y, points) in enumerate(layout):
            heading = ax.text(-.015, heading_y, f"{cause}  (n={eligible[cause]})",
                              transform=ax.get_yaxis_transform(),
                              ha="right", va="bottom", fontsize=8, weight="bold",
                              bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
            heading.set_gid(f"group-heading-{index}")
            for point_index, (y, row) in enumerate(points):
                identity = f"{index}-{point_index}"
                rate = row["rate_percent"]
                artists = ax.errorbar(
                    rate, y, xerr=[[max(0, rate - row["lower_percent"])],
                                   [max(0, row["upper_percent"] - rate)]],
                    fmt="o", color="#222222", ecolor="#666666",
                    markersize=3, elinewidth=.8, capsize=1.5, capthick=.7)
                artists.lines[0].set_gid(f"series-{identity}")
                for interval in artists.lines[2]:
                    interval.set_gid(f"interval-{identity}")
        ax.set_yticks([])
        ax.spines["left"].set_gid("occurrence-y-axis")
        ax.set_ylim(-.8, height - .5)
        ax.invert_yaxis()
        ax.set_xlim(-1, 101)
        ax.set_xticks([0, 25, 50, 75, 100])
        ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
        ax.set_xlabel("Failure Rate")
        ax.grid(axis="x", color="#ededed", linewidth=.6)
        ax.set_axisbelow(True)
        output_path = Path(output_path)
        if output_path.resolve() == Path(input_path).resolve():
            raise ValueError("Output must not overwrite input.")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=OUTPUT_DPI, facecolor="white", metadata={
            "Title": "Recent per-target occurrence by root cause — Wilson95"})
        plt.close(fig)
    return sum(eligible.values()), sum(unavailable.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    n, unavailable = plot(args.input, args.output)
    print(f"Wrote {args.output}: (n={n})")


if __name__ == "__main__":
    main()
