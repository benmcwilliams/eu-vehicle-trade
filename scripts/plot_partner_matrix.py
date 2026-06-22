#!/usr/bin/env python3
"""Create a 3x2 matrix of stacked EU vehicle-trade bar charts."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd


VEHICLE_TYPES = ["BEV", "PHEV", "ICE"]
CATEGORY_MAP = {"BEV": "BEV", "PHEV": "PHEV", "ICE": "ICE", "HEV": "ICE"}
DISPLAY_NAMES = {"BEV": "BEV", "PHEV": "PHEV", "ICE": "ICE incl. HEV"}
FLOWS = ["Imports", "Exports"]
PARTNERS = [
    "Other",
    "China",
    "Turkey",
    "Japan",
    "South Korea",
    "United States",
    "United Kingdom",
    "Switzerland",
]
COLORS = {
    "China": "#D73027",
    "Turkey": "#F28E2B",
    "Japan": "#4E79A7",
    "South Korea": "#8064A2",
    "United States": "#2A9D8F",
    "United Kingdom": "#8C564B",
    "Switzerland": "#E377C2",
    "Other": "#C9CDD3",
}


def plot_matrix(data: pd.DataFrame, output: Path, dpi: int = 220) -> None:
    required = {"year", "flow", "partner_name", "vehicle_type", "value_eur"}
    missing = required.difference(data.columns)
    if missing:
        raise ValueError(f"Input is missing columns: {sorted(missing)}")

    data = data.copy()
    data["vehicle_type"] = data["vehicle_type"].map(CATEGORY_MAP)
    data = data.loc[
        data["vehicle_type"].isin(VEHICLE_TYPES)
        & data["flow"].isin(FLOWS)
        & data["partner_name"].isin(PARTNERS)
    ].copy()
    data["value_bn_eur"] = data["value_eur"] / 1_000_000_000
    years = sorted(data["year"].unique())

    fig, axes = plt.subplots(
        nrows=len(VEHICLE_TYPES),
        ncols=2,
        figsize=(15, 11),
        sharex=True,
        constrained_layout=False,
    )

    for row, vehicle_type in enumerate(VEHICLE_TYPES):
        row_max = 0.0
        panels: list[tuple[plt.Axes, pd.DataFrame]] = []

        for col, flow in enumerate(FLOWS):
            ax = axes[row, col]
            panel = (
                data.loc[
                    (data["vehicle_type"] == vehicle_type)
                    & (data["flow"] == flow)
                ]
                .pivot_table(
                    index="year",
                    columns="partner_name",
                    values="value_bn_eur",
                    aggfunc="sum",
                    fill_value=0,
                )
                .reindex(index=years, columns=PARTNERS, fill_value=0)
            )
            panels.append((ax, panel))
            row_max = max(row_max, float(panel.sum(axis=1).max()))

            bottom = pd.Series(0.0, index=panel.index)
            for partner in PARTNERS:
                ax.bar(
                    panel.index,
                    panel[partner],
                    bottom=bottom,
                    width=0.82,
                    color=COLORS[partner],
                    label=partner,
                    linewidth=0,
                )
                bottom += panel[partner]

            ax.grid(axis="y", color="#D9DDE3", linewidth=0.7, alpha=0.8)
            ax.set_axisbelow(True)
            ax.spines[["top", "right"]].set_visible(False)
            ax.spines[["left", "bottom"]].set_color("#9AA1AA")
            ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("€{x:,.0f}"))
            ax.tick_params(axis="both", labelsize=9, colors="#3F4650")

        # Use the same scale for imports and exports within each vehicle row.
        upper = row_max * 1.08 if row_max else 1
        for ax, _ in panels:
            ax.set_ylim(0, upper)

        axes[row, 0].set_ylabel(
            f"{DISPLAY_NAMES[vehicle_type]}\n€ billion",
            fontsize=11,
            fontweight="bold",
            color="#243447",
            labelpad=12,
        )

    axes[0, 0].set_title("Imports", fontsize=14, fontweight="bold", pad=10)
    axes[0, 1].set_title("Exports", fontsize=14, fontweight="bold", pad=10)
    tick_years = [year for year in years if (year - years[0]) % 2 == 0]
    if years[-1] not in tick_years:
        tick_years.append(years[-1])
    for ax in axes[-1, :]:
        ax.set_xticks(tick_years)
        ax.set_xticklabels(tick_years, rotation=0)
        ax.set_xlabel("Year", fontsize=10)

    # Legend follows the named-partner reading order; Other remains the base stack.
    legend_order = [
        "China", "Turkey", "Japan", "South Korea",
        "United States", "United Kingdom", "Switzerland", "Other",
    ]
    handles, labels = axes[0, 0].get_legend_handles_labels()
    handle_map = dict(zip(labels, handles))
    fig.legend(
        [handle_map[name] for name in legend_order],
        legend_order,
        ncol=4,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.925),
        frameon=False,
        fontsize=10,
    )
    fig.suptitle(
        "EU27 extra-EU vehicle trade by powertrain and partner",
        fontsize=18,
        fontweight="bold",
        color="#17365D",
        y=0.995,
    )
    fig.text(
        0.5,
        0.965,
        "Annual trade value; ICE includes non-plug-in hybrids (HEV)",
        ha="center",
        fontsize=10.5,
        color="#56616F",
    )
    fig.text(
        0.01,
        0.008,
        "Source: Eurostat Comext DS-045409. Current euros; Other = EU extra minus the seven named partners.",
        fontsize=8.5,
        color="#616A75",
    )
    fig.subplots_adjust(top=0.855, bottom=0.055, left=0.08, right=0.985, hspace=0.28, wspace=0.14)

    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=dpi, bbox_inches="tight", facecolor="white")
    fig.savefig(output.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/processed/plot_vehicle_type.csv"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("figures/partner_matrix.png"),
    )
    parser.add_argument("--dpi", type=int, default=220)
    args = parser.parse_args()

    plot_matrix(pd.read_csv(args.input), args.output, args.dpi)
    print(f"Saved {args.output} and {args.output.with_suffix('.pdf')}")


if __name__ == "__main__":
    main()
