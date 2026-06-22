#!/usr/bin/env python3
"""Plot EU extra-EU imports, exports, and net exports by vehicle type."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd


VEHICLE_TYPES = ["ICE", "PHEV", "BEV"]
CATEGORY_MAP = {"ICE": "ICE", "HEV": "ICE", "PHEV": "PHEV", "BEV": "BEV"}
COLORS = {
    "ICE": "#566573",
    "PHEV": "#59A14F",
    "BEV": "#4E79A7",
}


def prepare_data(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    required = {
        "year", "flow", "partner_code", "vehicle_type", "value_eur"
    }
    missing = required.difference(data.columns)
    if missing:
        raise ValueError(f"Input is missing columns: {sorted(missing)}")

    data = data.copy()
    data["vehicle_type"] = data["vehicle_type"].map(CATEGORY_MAP)
    extra_eu = data.loc[
        (data["partner_code"] == "EXT_EU27_2020")
        & data["vehicle_type"].isin(VEHICLE_TYPES)
    ].copy()
    totals = (
        extra_eu.groupby(["year", "flow", "vehicle_type"], as_index=False)[
            "value_eur"
        ]
        .sum()
    )
    totals["value_bn_eur"] = totals["value_eur"] / 1_000_000_000

    imports = (
        totals.loc[totals["flow"] == "Imports"]
        .pivot(index="year", columns="vehicle_type", values="value_bn_eur")
        .reindex(columns=VEHICLE_TYPES, fill_value=0)
        .fillna(0)
    )
    exports = (
        totals.loc[totals["flow"] == "Exports"]
        .pivot(index="year", columns="vehicle_type", values="value_bn_eur")
        .reindex(index=imports.index, columns=VEHICLE_TYPES, fill_value=0)
        .fillna(0)
    )
    return imports, exports, exports - imports


def stacked_positive(ax: plt.Axes, panel: pd.DataFrame) -> None:
    bottom = np.zeros(len(panel))
    for vehicle_type in VEHICLE_TYPES:
        values = panel[vehicle_type].to_numpy()
        ax.bar(
            panel.index,
            values,
            bottom=bottom,
            width=0.82,
            color=COLORS[vehicle_type],
            label=vehicle_type,
            linewidth=0,
        )
        bottom += values


def stacked_diverging(ax: plt.Axes, panel: pd.DataFrame) -> None:
    positive_bottom = np.zeros(len(panel))
    negative_bottom = np.zeros(len(panel))
    for vehicle_type in VEHICLE_TYPES:
        values = panel[vehicle_type].to_numpy()
        positive = np.where(values > 0, values, 0)
        negative = np.where(values < 0, values, 0)
        ax.bar(
            panel.index,
            positive,
            bottom=positive_bottom,
            width=0.82,
            color=COLORS[vehicle_type],
            label=vehicle_type,
            linewidth=0,
        )
        ax.bar(
            panel.index,
            negative,
            bottom=negative_bottom,
            width=0.82,
            color=COLORS[vehicle_type],
            linewidth=0,
        )
        positive_bottom += positive
        negative_bottom += negative


def style_axis(ax: plt.Axes) -> None:
    ax.grid(axis="y", color="#D9DDE3", linewidth=0.7, alpha=0.85)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#9AA1AA")
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("€{x:,.0f}"))
    ax.tick_params(axis="both", labelsize=9, colors="#3F4650")
    ax.set_ylabel("€ billion", fontsize=10, color="#243447")


def plot_trade_totals(data: pd.DataFrame, output: Path, dpi: int = 220) -> None:
    imports, exports, net_exports = prepare_data(data)
    years = imports.index.tolist()

    fig, axes = plt.subplots(3, 1, figsize=(15, 12), sharex=True)
    stacked_positive(axes[0], imports)
    stacked_positive(axes[1], exports)
    stacked_diverging(axes[2], net_exports)

    trade_upper = max(
        float(imports.sum(axis=1).max()),
        float(exports.sum(axis=1).max()),
    ) * 1.08
    axes[0].set_ylim(0, trade_upper)
    axes[1].set_ylim(0, trade_upper)

    positive_net = net_exports.clip(lower=0).sum(axis=1)
    negative_net = net_exports.clip(upper=0).sum(axis=1)
    net_lower = min(-1.0, float(negative_net.min()) * 1.25)
    net_upper = max(1.0, float(positive_net.max()) * 1.08)
    axes[2].set_ylim(net_lower, net_upper)
    axes[2].axhline(0, color="#27313C", linewidth=1.0)

    titles = [
        "Imports into the EU",
        "Exports from the EU",
        "Net exports (exports − imports)",
    ]
    for ax, title in zip(axes, titles):
        style_axis(ax)
        ax.set_title(title, loc="left", fontsize=13, fontweight="bold", color="#243447")

    tick_years = [year for year in years if (year - years[0]) % 2 == 0]
    if years[-1] not in tick_years:
        tick_years.append(years[-1])
    axes[2].set_xticks(tick_years)
    axes[2].set_xticklabels(tick_years)
    axes[2].set_xlabel("Year", fontsize=10)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        ncol=4,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.945),
        frameon=False,
        fontsize=10.5,
    )
    fig.suptitle(
        "EU27 extra-EU vehicle trade by powertrain",
        fontsize=18,
        fontweight="bold",
        color="#17365D",
        y=0.985,
    )
    fig.text(
        0.5,
        0.958,
        "Annual trade value; ICE includes non-plug-in hybrids (HEV)",
        ha="center",
        fontsize=10.5,
        color="#56616F",
    )
    fig.text(
        0.01,
        0.008,
        "Source: Eurostat Comext DS-045409. Current euros. Net exports = exports minus imports.",
        fontsize=8.5,
        color="#616A75",
    )
    fig.subplots_adjust(top=0.91, bottom=0.06, left=0.07, right=0.985, hspace=0.32)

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
        default=Path("figures/trade_totals.png"),
    )
    parser.add_argument("--dpi", type=int, default=220)
    args = parser.parse_args()

    plot_trade_totals(pd.read_csv(args.input), args.output, args.dpi)
    print(f"Saved {args.output} and {args.output.with_suffix('.pdf')}")


if __name__ == "__main__":
    main()
