#!/usr/bin/env python3
"""Compare EU vehicle imports and exports in 2017 and 2025."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd


YEARS = [2017, 2025]
CATEGORIES = ["BEV", "PHEV", "ICE"]
CATEGORY_MAP = {"BEV": "BEV", "PHEV": "PHEV", "ICE": "ICE", "HEV": "ICE"}
DISPLAY_NAMES = {"BEV": "BEV", "PHEV": "PHEV", "ICE": "ICE incl. HEV"}
YEAR_COLORS = {2017: "#9DB7D5", 2025: "#245A8D"}


def prepare_data(data: pd.DataFrame) -> pd.DataFrame:
    required = {"year", "flow", "partner_code", "vehicle_type", "value_eur"}
    missing = required.difference(data.columns)
    if missing:
        raise ValueError(f"Input is missing columns: {sorted(missing)}")

    data = data.loc[
        data["partner_code"].eq("EXT_EU27_2020")
        & data["year"].isin(YEARS)
    ].copy()
    data["category"] = data["vehicle_type"].map(CATEGORY_MAP)
    data = data.dropna(subset=["category"])
    grouped = (
        data.groupby(["year", "flow", "category"], as_index=False)["value_eur"]
        .sum()
    )
    grouped["value_bn_eur"] = grouped["value_eur"] / 1_000_000_000
    return grouped


def plot_comparison(data: pd.DataFrame, output: Path, dpi: int = 220) -> None:
    grouped = prepare_data(data)
    lookup = grouped.set_index(["year", "flow", "category"])["value_bn_eur"]

    fig, ax = plt.subplots(figsize=(13, 7.2))
    category_y = np.arange(len(CATEGORIES))
    bar_height = 0.30
    offsets = {2017: -0.18, 2025: 0.18}

    max_value = 0.0
    for year in YEARS:
        imports = np.array([
            float(lookup.get((year, "Imports", category), 0))
            for category in CATEGORIES
        ])
        exports = np.array([
            float(lookup.get((year, "Exports", category), 0))
            for category in CATEGORIES
        ])
        y = category_y + offsets[year]
        color = YEAR_COLORS[year]
        ax.barh(y, -imports, height=bar_height, color=color, label=str(year))
        ax.barh(y, exports, height=bar_height, color=color)
        max_value = max(max_value, float(imports.max()), float(exports.max()))

        for ypos, value in zip(y, imports):
            ax.text(
                -value - max_value * 0.018,
                ypos,
                f"€{value:.1f}",
                ha="right",
                va="center",
                fontsize=9,
                color="#263442",
            )
        for ypos, value in zip(y, exports):
            ax.text(
                value + max_value * 0.018,
                ypos,
                f"€{value:.1f}",
                ha="left",
                va="center",
                fontsize=9,
                color="#263442",
            )

    limit = max_value * 1.18
    ax.set_xlim(-limit, limit)
    ax.axvline(0, color="#27313C", linewidth=1.1)
    ax.set_yticks(category_y)
    ax.set_yticklabels(
        [DISPLAY_NAMES[category] for category in CATEGORIES],
        fontsize=12,
        fontweight="bold",
        color="#243447",
    )
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(
        mtick.FuncFormatter(lambda value, _: f"€{abs(value):.0f}")
    )
    ax.grid(axis="x", color="#D9DDE3", linewidth=0.7, alpha=0.85)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#9AA1AA")
    ax.tick_params(axis="x", labelsize=9, colors="#3F4650")
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("Annual trade value (€ billion)", fontsize=10)

    ax.text(
        0.23,
        1.025,
        "← Imports into the EU",
        transform=ax.transAxes,
        ha="center",
        fontsize=12,
        fontweight="bold",
        color="#243447",
    )
    ax.text(
        0.77,
        1.025,
        "Exports from the EU →",
        transform=ax.transAxes,
        ha="center",
        fontsize=12,
        fontweight="bold",
        color="#243447",
    )
    ax.legend(
        ncol=2,
        loc="lower center",
        bbox_to_anchor=(0.5, -0.19),
        frameon=False,
    )
    fig.suptitle(
        "EU27 extra-EU vehicle trade: 2017 versus 2025",
        fontsize=18,
        fontweight="bold",
        color="#17365D",
        y=0.99,
    )
    fig.text(
        0.01,
        0.012,
        "Source: Eurostat Comext DS-045409. Current euros.",
        fontsize=8.5,
        color="#616A75",
    )
    fig.subplots_adjust(top=0.84, bottom=0.20, left=0.13, right=0.97)

    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=dpi, bbox_inches="tight", facecolor="white")
    fig.savefig(output.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/processed/trade_product_long.csv"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("figures/year_comparison.png"),
    )
    parser.add_argument("--dpi", type=int, default=220)
    args = parser.parse_args()

    plot_comparison(pd.read_csv(args.input), args.output, args.dpi)
    print(f"Saved {args.output} and {args.output.with_suffix('.pdf')}")


if __name__ == "__main__":
    main()
