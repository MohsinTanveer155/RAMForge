"""Recreate the comparison from the two adjacent CSV exports."""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parent


def plot():
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.5))
    fig.patch.set_facecolor("#101a29")
    fig.subplots_adjust(left=0.065, right=0.975, top=0.73, bottom=0.18, wspace=0.28)
    fig.text(
        0.04,
        0.894,
        "RAMForge   /   Scaling measurements",
        fontsize=18,
        color="white",
        weight="bold",
    )
    for dataset, title, color in [
        ("matrix", "Matrix  ·  128 MiB", "#47e1ba"),
        ("images", "517 frames  ·  2 GiB", "#95b7ff"),
    ]:
        with (ROOT / f"{dataset}.csv").open() as file:
            rows = list(csv.DictReader(file))
        x = [int(row["workers"]) for row in rows]
        for ax, col in zip(axes, ["seconds", "speedup", "efficiency_pct"]):
            y = [float(row[col]) for row in rows]
            ax.plot(x, y, "o-", color=color, linewidth=2.4, label=title)
            ax.set_xticks(x)
    for ax, title in zip(
        axes, ["Median time (s)", "Speedup (×)", "Parallel efficiency"]
    ):
        ax.set_facecolor("#101a29")
        ax.set_ylim(bottom=0)
        ax.set_title(title, color="white", loc="left", pad=11)
        ax.set_xlabel("Workers", color="#cfdaeb", labelpad=7)
        ax.grid(axis="y", color="#304158")
        ax.spines[:].set_visible(False)
        ax.tick_params(colors="#cfdaeb", length=0, pad=6)
    axes[2].yaxis.set_major_formatter(PercentFormatter(100))
    fig.legend(
        *axes[0].get_legend_handles_labels(),
        loc="upper right",
        ncol=2,
        bbox_to_anchor=(0.98, 0.965),
        frameon=False,
        labelcolor="white",
        fontsize=11,
    )
    fig.savefig(ROOT / "scaling.png", dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    plot()
