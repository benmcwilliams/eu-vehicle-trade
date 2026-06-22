#!/usr/bin/env python3
"""Validate the committed EU vehicle-trade dataset."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def validate(data_dir: Path) -> None:
    trade = pd.read_csv(data_dir / "trade_product_long.csv")
    reconciliation = pd.read_csv(data_dir / "reconciliation.csv")

    years = sorted(trade["year"].unique())
    if years != list(range(2017, 2026)):
        raise AssertionError(f"Unexpected year coverage: {years}")

    other = trade.loc[trade["partner_scope"] == "residual", "value_eur"]
    if (other < -0.5).any():
        raise AssertionError("Residual Other contains negative trade values")

    classified = trade.loc[trade["product_scope"] == "classified"].copy()
    keys = ["year", "flow_code", "product_code"]
    aggregate = (
        classified.loc[classified["partner_scope"] == "aggregate"]
        .set_index(keys)["value_eur"]
        .sort_index()
    )
    components = (
        classified.loc[classified["partner_scope"].isin(["selected", "residual"])]
        .groupby(keys)["value_eur"]
        .sum()
        .sort_index()
    )
    difference = aggregate.subtract(components, fill_value=0)
    if difference.abs().max() > 0.5:
        raise AssertionError(
            "Named partners plus Other do not reconcile to extra-EU totals"
        )

    hs_difference = reconciliation["reconciliation_difference_eur"].abs().max()
    if hs_difference > 0.5:
        raise AssertionError("HS6 products and controls do not reconcile to HS4 8703")

    print(f"Validated {years[0]}–{years[-1]}")
    print("Named partners + Other = extra-EU total")
    print("Classified products + controls = HS4 8703")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir", type=Path, default=Path("data/processed")
    )
    args = parser.parse_args()
    validate(args.data_dir)


if __name__ == "__main__":
    main()

