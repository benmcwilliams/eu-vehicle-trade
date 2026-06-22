#!/usr/bin/env python3
"""Plot a partner-by-flow matrix with vehicle types as stacked colors."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd


PARTNERS = [
    "China", "Turkey", "Japan", "South Korea", "United States",
    "United Kingdom", "Switzerland", "Other",
]
FLOWS = ["Imports", "Exports"]
VEHICLE_TYPES = ["ICE", "PHEV", "BEV"]
CATEGORY_MAP = {"ICE": "ICE", "HEV": "ICE", "PHEV": "PHEV", "BEV": "BEV"}
DISPLAY_NAMES = {"ICE": "ICE incl. HEV", "PHEV": "PHEV", "BEV": "BEV"}
COLORS = {"ICE": "#566573", "PHEV": "#59A14F", "BEV": "#4E79A7"}


def plot_matrix(data: pd.DataFrame, output: Path, dpi: int = 220) -> None:
    required = {"year", "flow", "partner_name", "vehicle_type", "value_eur"}
    missing = required.difference(data.columns)
    if missing:
        raise ValueError(f"Input is missing columns: {sorted(missing)}")

    data = data.copy()
    data["vehicle_type"] = data["vehicle_type"].map(CATEGORY_MAP)
    data = data.loc[
        data["partner_name"].isin(PARTNERS)
        & data["flow"].isin(FLOWS)
        & data["vehicle_type"].isin(VEHICLE_TYPES)
    ]
    data["value_bn_eur"] = data["value_eur"] / 1_000_000_000
    years = sorted(data["year"].unique())

    fig, axes = plt.subplots(
        nrows=len(PARTNERS),
        ncols=2,
        figsize=(15, 23.5),
        sharex=True,
    )

    for row, partner in enumerate(PARTNERS):
        row_max = 0.0
        row_axes = []

        for col, flow in enumerate(FLOWS):
            ax = axes[row, col]
            panel = (
                data.loc[
                    (data["partner_name"] == partner)
                    & (data["flow"] == flow)
                ]
                .pivot_table(
                    index="year",
                    columns="vehicle_type",
                    values="value_bn_eur",
                    aggfunc="sum",
                    fill_value=0,
                )
                .reindex(index=years, columns=VEHICLE_TYPES, fill_value=0)
            )
            row_max = max(row_max, float(panel.sum(axis=1).max()))
            row_axes.append(ax)

            bottom = pd.Series(0.0, index=panel.index)
            for vehicle_type in VEHICLE_TYPES:
                ax.bar(
                    panel.index,
                    panel[vehicle_type],
                    bottom=bottom,
                    width=0.82,
                    color=COLORS[vehicle_type],
                    label=DISPLAY_NAMES[vehicle_type],
                    linewidth=0,
                )
                bottom += panel[vehicle_type]

            ax.grid(axis="y", color="#D9DDE3", linewidth=0.7, alpha=0.85)
            ax.set_axisbelow(True)
            ax.spines[["top", "right"]].set_visible(False)
            ax.spines[["left", "bottom"]].set_color("#9AA1AA")
            ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("€{x:,.0f}"))
            ax.tick_params(axis="both", labelsize=9, colors="#3F4650")

        upper = row_max * 1.10 if row_max else 1
        for ax in row_axes:
            ax.set_ylim(0, upper)

        row_label = "Other extra-EU" if partner == "Other" else partner
        axes[row, 0].set_ylabel(
            f"{row_label}\n€ billion",
            fontsize=10.5,
            fontweight="bold",
            color="#243447",
            labelpad=12,
        )

    axes[0, 0].set_title("Imports", fontsize=14, fontweight="bold", pad=9)
    axes[0, 1].set_title("Exports", fontsize=14, fontweight="bold", pad=9)
    tick_years = [year for year in years if (year - years[0]) % 2 == 0]
    if years[-1] not in tick_years:
        tick_years.append(years[-1])
    for ax in axes[-1, :]:
        ax.set_xticks(tick_years)
        ax.set_xticklabels(tick_years)
        ax.set_xlabel("Year", fontsize=10)

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        ncol=3,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.958),
        frameon=False,
        fontsize=10.5,
    )
    fig.suptitle(
        "EU27 extra-EU vehicle trade by partner and powertrain",
        fontsize=18,
        fontweight="bold",
        color="#17365D",
        y=0.992,
    )
    fig.text(
        0.01,
        0.008,
        "Source: Eurostat Comext DS-045409. Current euros; Other = EU extra minus the seven named partners.",
        fontsize=8.5,
        color="#616A75",
    )
    fig.subplots_adjust(
        top=0.925,
        bottom=0.045,
        left=0.10,
        right=0.985,
        hspace=0.31,
        wspace=0.14,
    )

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
        default=Path("figures/country_matrix.png"),
    )
    parser.add_argument("--dpi", type=int, default=220)
    args = parser.parse_args()

    plot_matrix(pd.read_csv(args.input), args.output, args.dpi)
    print(f"Saved {args.output} and {args.output.with_suffix('.pdf')}")


if __name__ == "__main__":
    main()
