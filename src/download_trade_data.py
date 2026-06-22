#!/usr/bin/env python3
"""Download plot-ready EU vehicle trade data from Eurostat Comext.

The script fetches annual EU27 (current composition) imports and exports for
stable HS6 passenger-vehicle powertrain headings and selected partners. The
four-way classification is used from 2017, when HEV/PHEV/BEV headings became
separately identifiable. Control headings reconcile the result to HS4 8703.
"""

from __future__ import annotations

import argparse
import io
import time
from pathlib import Path

import pandas as pd
import requests


DATASET = "DS-045409"
API_URL = (
    "https://ec.europa.eu/eurostat/api/comext/dissemination/"
    "sdmx/2.1/data/{dataset}/{key}"
)
REPORTER = "EU27_2020"
INDICATOR = "VALUE_IN_EUROS"

PRODUCT_TYPES = {
    "870321": "ICE", "870322": "ICE", "870323": "ICE",
    "870324": "ICE", "870331": "ICE", "870332": "ICE",
    "870333": "ICE",
    "870340": "HEV", "870350": "HEV",
    "870360": "PHEV", "870370": "PHEV",
    "870380": "BEV",
}

CONTROL_CODES = {
    "870310": "SPECIAL",
    "870390": "OTHER_POWERTRAIN",
    "8703": "ALL_8703",
}
ALL_PRODUCTS = {**PRODUCT_TYPES, **CONTROL_CODES}

PARTNERS = {
    "CN": "China",
    "TR": "Turkey",
    "JP": "Japan",
    "KR": "South Korea",
    "US": "United States",
    "GB": "United Kingdom",
    "CH": "Switzerland",
    "EXT_EU27_2020": "EU extra",
}
SELECTED_CODES = ["CN", "TR", "JP", "KR", "US", "GB", "CH"]
FLOWS = {"1": "Imports", "2": "Exports"}


def request_tsv(start_year: int, timeout: int = 120, retries: int = 4) -> list[str]:
    """Fetch all requested data in small batches accepted by Comext."""
    products = list(ALL_PRODUCTS)
    product_batches = [products[i:i + 4] for i in range(0, len(products), 4)]
    params = {"startPeriod": start_year, "format": "TSV"}
    headers = {"User-Agent": "eu-vehicle-trade/3.0"}
    results: list[str] = []

    for batch_number, product_batch in enumerate(product_batches, start=1):
        key = ".".join(
            [
                "A",
                REPORTER,
                "+".join(PARTNERS),
                "+".join(product_batch),
                "+".join(FLOWS),
                INDICATOR,
            ]
        )
        url = API_URL.format(dataset=DATASET, key=key)
        for attempt in range(1, retries + 1):
            try:
                response = requests.get(
                    url, params=params, headers=headers, timeout=timeout
                )
                response.raise_for_status()
                if "\\TIME_PERIOD" not in response.text:
                    raise RuntimeError("Unexpected Eurostat response format")
                results.append(response.text)
                print(f"Downloaded batch {batch_number}/{len(product_batches)}")
                break
            except (requests.RequestException, RuntimeError):
                if attempt == retries:
                    raise
                time.sleep(2 ** attempt)

    return results


def parse_eurostat_tsv(texts: list[str], start_year: int) -> pd.DataFrame:
    """Convert Eurostat's wide TSV response into a complete tidy panel."""
    wide = pd.concat(
        [pd.read_csv(io.StringIO(text), sep="\t", dtype=str) for text in texts],
        ignore_index=True,
    )
    dimension_col = wide.columns[0]
    dimensions = wide.pop(dimension_col).str.split(",", expand=True)
    dimensions.columns = [
        "frequency", "reporter_code", "partner_code", "product_code",
        "flow_code", "indicator",
    ]
    wide = pd.concat([dimensions, wide], axis=1)

    year_cols = [c for c in wide.columns if str(c).strip().isdigit()]
    wide = wide.rename(columns={c: str(c).strip() for c in year_cols})
    years = sorted({int(str(c).strip()) for c in year_cols if int(str(c).strip()) >= start_year})

    observed = wide.melt(
        id_vars=list(dimensions.columns),
        value_vars=[str(year) for year in years],
        var_name="year",
        value_name="raw_value",
    )
    observed["year"] = observed["year"].astype(int)
    observed["reported_value_eur"] = pd.to_numeric(
        observed["raw_value"].str.extract(r"([-+]?\d+(?:\.\d+)?)", expand=False),
        errors="coerce",
    )

    # Reindex to the expected grid. A missing Eurostat observation is retained
    # in `is_reported` and treated as zero only in the plot-ready value field.
    grid = pd.MultiIndex.from_product(
        [years, FLOWS, PARTNERS, ALL_PRODUCTS],
        names=["year", "flow_code", "partner_code", "product_code"],
    ).to_frame(index=False)
    keep = observed[[
        "year", "flow_code", "partner_code", "product_code",
        "reported_value_eur",
    ]]
    panel = grid.merge(
        keep,
        on=["year", "flow_code", "partner_code", "product_code"],
        how="left",
        validate="one_to_one",
    )
    panel["is_reported"] = panel["reported_value_eur"].notna()
    active_years = panel.groupby("year")["is_reported"].any()
    panel = panel.loc[panel["year"].isin(active_years[active_years].index)].copy()
    panel["value_eur"] = panel["reported_value_eur"].fillna(0.0)
    panel["flow"] = panel["flow_code"].map(FLOWS)
    panel["partner_name"] = panel["partner_code"].map(PARTNERS)
    panel["vehicle_type"] = panel["product_code"].map(ALL_PRODUCTS)
    panel["product_scope"] = panel["product_code"].map(
        lambda code: "classified" if code in PRODUCT_TYPES else (
            "total" if code == "8703" else "control"
        )
    )
    panel["partner_scope"] = panel["partner_code"].map(
        lambda code: "aggregate" if code == "EXT_EU27_2020" else "selected"
    )
    return panel


def add_other(panel: pd.DataFrame) -> pd.DataFrame:
    """Add Other = extra-EU total minus the seven selected partners."""
    keys = ["year", "flow_code", "product_code"]
    extra = (
        panel.loc[panel["partner_code"] == "EXT_EU27_2020", keys + ["value_eur"]]
        .rename(columns={"value_eur": "extra_eu_value"})
    )
    selected = (
        panel.loc[panel["partner_code"].isin(SELECTED_CODES)]
        .groupby(keys, as_index=False)["value_eur"]
        .sum()
        .rename(columns={"value_eur": "selected_value"})
    )
    other = extra.merge(selected, on=keys, validate="one_to_one")
    other["value_eur"] = other["extra_eu_value"] - other["selected_value"]
    other["reported_value_eur"] = other["value_eur"]
    other["is_reported"] = True
    other["flow"] = other["flow_code"].map(FLOWS)
    other["partner_code"] = "OTHER"
    other["partner_name"] = "Other"
    other["partner_scope"] = "residual"
    other["vehicle_type"] = other["product_code"].map(ALL_PRODUCTS)
    other["product_scope"] = other["product_code"].map(
        lambda code: "classified" if code in PRODUCT_TYPES else (
            "total" if code == "8703" else "control"
        )
    )
    other = other[panel.columns]
    return pd.concat([panel, other], ignore_index=True)


def make_outputs(panel: pd.DataFrame, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    sort_cols = ["year", "flow", "partner_scope", "partner_name", "vehicle_type", "product_code"]
    panel = panel.sort_values(sort_cols).reset_index(drop=True)
    panel.to_csv(output_dir / "trade_product_long.csv", index=False)

    plot_base = panel.loc[
        panel["partner_scope"].isin(["selected", "residual"])
        & panel["product_scope"].eq("classified")
    ]
    plot_vehicle = (
        plot_base.groupby(
            ["year", "flow_code", "flow", "partner_code", "partner_name", "vehicle_type"],
            as_index=False,
        )["value_eur"].sum()
    )
    plot_vehicle["value_bn_eur"] = plot_vehicle["value_eur"] / 1_000_000_000
    plot_vehicle.to_csv(output_dir / "plot_vehicle_type.csv", index=False)

    plot_partner = (
        plot_base.groupby(
            ["year", "flow_code", "flow", "partner_code", "partner_name"],
            as_index=False,
        )["value_eur"].sum()
    )
    plot_partner["value_bn_eur"] = plot_partner["value_eur"] / 1_000_000_000
    plot_partner.to_csv(output_dir / "plot_partner_total.csv", index=False)

    quality = (
        panel.loc[
            (panel["partner_scope"] != "residual")
            & panel["product_scope"].eq("classified")
        ]
        .groupby(["year", "flow", "partner_name"], as_index=False)
        .agg(
            expected_observations=("is_reported", "size"),
            reported_observations=("is_reported", "sum"),
            value_eur=("value_eur", "sum"),
        )
    )
    quality["coverage_pct"] = (
        quality["reported_observations"] / quality["expected_observations"]
    )
    quality.to_csv(output_dir / "data_quality.csv", index=False)

    queried = panel.loc[panel["partner_scope"] != "residual"].copy()
    keys = ["year", "flow_code", "flow", "partner_code", "partner_name"]
    classified = (
        queried.loc[queried["product_scope"] == "classified"]
        .groupby(keys, as_index=False)["value_eur"].sum()
        .rename(columns={"value_eur": "classified_value_eur"})
    )
    controls = (
        queried.loc[queried["product_code"].isin(CONTROL_CODES)]
        .pivot_table(
            index=keys,
            columns="product_code",
            values="value_eur",
            aggfunc="sum",
            fill_value=0,
        )
        .reset_index()
        .rename(columns={
            "870310": "special_value_eur",
            "870390": "other_powertrain_value_eur",
            "8703": "all_8703_value_eur",
        })
    )
    reconciliation = classified.merge(controls, on=keys, validate="one_to_one")
    reconciliation["component_sum_eur"] = (
        reconciliation["classified_value_eur"]
        + reconciliation["special_value_eur"]
        + reconciliation["other_powertrain_value_eur"]
    )
    reconciliation["reconciliation_difference_eur"] = (
        reconciliation["all_8703_value_eur"]
        - reconciliation["component_sum_eur"]
    )
    reconciliation["classified_share_pct"] = (
        reconciliation["classified_value_eur"]
        / reconciliation["all_8703_value_eur"].replace(0, pd.NA)
    )
    reconciliation.to_csv(output_dir / "reconciliation.csv", index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-year", type=int, default=2017)
    parser.add_argument(
        "--output-dir", type=Path, default=Path("data/processed")
    )
    args = parser.parse_args()

    texts = request_tsv(args.start_year)
    panel = add_other(parse_eurostat_tsv(texts, args.start_year))
    make_outputs(panel, args.output_dir)
    print(f"Saved clean trade data to {args.output_dir.resolve()}")


if __name__ == "__main__":
    main()
