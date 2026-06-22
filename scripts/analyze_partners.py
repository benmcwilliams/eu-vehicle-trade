#!/usr/bin/env python3
"""Identify the largest country components of residual Other vehicle trade."""

from __future__ import annotations

import io
import time

import pandas as pd
import pycountry
import requests


BASE_URL = (
    "https://ec.europa.eu/eurostat/api/comext/dissemination/"
    "sdmx/2.1/data/DS-045409/{key}"
)
PRODUCT_TYPES = {
    "870321": "ICE", "870322": "ICE", "870323": "ICE",
    "870324": "ICE", "870331": "ICE", "870332": "ICE",
    "870333": "ICE", "870340": "ICE", "870350": "ICE",
    "870360": "PHEV", "870370": "PHEV", "870380": "BEV",
}
SELECTED = {"CN", "TR", "JP", "KR", "US", "GB", "CH"}
EU27 = {
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR",
    "DE", "GR", "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL",
    "PL", "PT", "RO", "SK", "SI", "ES", "SE",
}
NAME_OVERRIDES = {"XK": "Kosovo"}
FLOWS = {"1": "Imports", "2": "Exports"}


def fetch() -> pd.DataFrame:
    products = list(PRODUCT_TYPES)
    texts = []
    for start in range(0, len(products), 4):
        batch = products[start:start + 4]
        # Blank partner position requests every available partner.
        key = ".".join([
            "A", "EU27_2020", "", "+".join(batch), "1+2", "VALUE_IN_EUROS"
        ])
        for attempt in range(1, 5):
            try:
                response = requests.get(
                    BASE_URL.format(key=key),
                    params={"startPeriod": 2017, "endPeriod": 2025, "format": "TSV"},
                    headers={"User-Agent": "eu-vehicle-trade-partner-check/1.0"},
                    timeout=180,
                )
                response.raise_for_status()
                texts.append(response.text)
                break
            except requests.RequestException:
                if attempt == 4:
                    raise
                time.sleep(2 ** attempt)

    frames = []
    for text in texts:
        wide = pd.read_csv(io.StringIO(text), sep="\t", dtype=str)
        dimensions = wide.pop(wide.columns[0]).str.split(",", expand=True)
        dimensions.columns = [
            "frequency", "reporter_code", "partner_code", "product_code",
            "flow_code", "indicator",
        ]
        wide = pd.concat([dimensions, wide], axis=1)
        year_cols = [column for column in wide.columns if str(column).strip().isdigit()]
        wide = wide.rename(columns={column: str(column).strip() for column in year_cols})
        long = wide.melt(
            id_vars=list(dimensions.columns),
            value_vars=[str(year) for year in range(2017, 2026)],
            var_name="year",
            value_name="raw_value",
        )
        long["value_eur"] = pd.to_numeric(
            long["raw_value"].str.extract(r"([-+]?\d+(?:\.\d+)?)", expand=False),
            errors="coerce",
        )
        frames.append(long.dropna(subset=["value_eur"]))

    data = pd.concat(frames, ignore_index=True)
    data["year"] = data["year"].astype(int)
    data["flow"] = data["flow_code"].map(FLOWS)
    data["category"] = data["product_code"].map(PRODUCT_TYPES)
    return data


def country_name(code: str) -> str | None:
    if code in NAME_OVERRIDES:
        return NAME_OVERRIDES[code]
    country = pycountry.countries.get(alpha_2=code)
    return country.name if country else None


def rankings(data: pd.DataFrame, years: list[int], label: str) -> None:
    subset = data.loc[data["year"].isin(years)]
    extra = (
        subset.loc[subset["partner_code"] == "EXT_EU27_2020"]
        .groupby("flow")["value_eur"].sum()
    )
    selected = (
        subset.loc[subset["partner_code"].isin(SELECTED)]
        .groupby("flow")["value_eur"].sum()
    )
    other_denominator = extra - selected

    all_countries = subset.loc[
        subset["partner_code"].str.fullmatch(r"[A-Z]{2}", na=False)
        & ~subset["partner_code"].isin(EU27)
    ].copy()
    all_countries["country_name"] = all_countries["partner_code"].map(country_name)
    all_countries = all_countries.dropna(subset=["country_name"])
    countries = all_countries.loc[
        ~all_countries["partner_code"].isin(SELECTED)
    ].copy()

    if years == [2025]:
        bev_export_denominator = subset.loc[
            (subset["partner_code"] == "EXT_EU27_2020")
            & (subset["flow"] == "Exports")
            & (subset["category"] == "BEV"),
            "value_eur",
        ].sum()
        bev_export_markets = (
            all_countries.loc[
                (all_countries["flow"] == "Exports")
                & (all_countries["category"] == "BEV")
            ]
            .groupby(["partner_code", "country_name"], as_index=False)["value_eur"]
            .sum()
            .sort_values("value_eur", ascending=False)
            .head(10)
        )
        bev_export_markets["value_bn_eur"] = (
            bev_export_markets["value_eur"] / 1_000_000_000
        )
        bev_export_markets["share_of_extra_eu_bev_exports_pct"] = (
            bev_export_markets["value_eur"] / bev_export_denominator * 100
        )
        print(
            "\n2025: leading BEV export markets; "
            f"total extra-EU BEV exports €{bev_export_denominator / 1e9:.3f}bn"
        )
        print(
            bev_export_markets[
                [
                    "partner_code", "country_name", "value_bn_eur",
                    "share_of_extra_eu_bev_exports_pct",
                ]
            ].to_string(index=False)
        )

    print(f"\n{label}: top residual-Other countries by total classified vehicle trade")
    for flow in ["Imports", "Exports"]:
        totals = (
            countries.loc[countries["flow"] == flow]
            .groupby(["partner_code", "country_name"], as_index=False)["value_eur"]
            .sum()
            .sort_values("value_eur", ascending=False)
            .head(5)
        )
        totals["value_bn_eur"] = totals["value_eur"] / 1_000_000_000
        totals["share_of_other_pct"] = (
            totals["value_eur"] / other_denominator[flow] * 100
        )
        print(f"\n{flow}; Other denominator €{other_denominator[flow] / 1e9:.3f}bn")
        print(totals[["partner_code", "country_name", "value_bn_eur", "share_of_other_pct"]].to_string(index=False))
        print(
            "Top 3 combined share: "
            f"{totals.head(3)['value_eur'].sum() / other_denominator[flow] * 100:.2f}%"
        )

    if years == [2025]:
        print("\n2025 category detail: top 3 within residual Other")
        for flow in ["Imports", "Exports"]:
            for category in ["BEV", "PHEV", "ICE"]:
                denominator = (
                    subset.loc[
                        (subset["partner_code"] == "EXT_EU27_2020")
                        & (subset["flow"] == flow)
                        & (subset["category"] == category),
                        "value_eur",
                    ].sum()
                    - subset.loc[
                        subset["partner_code"].isin(SELECTED)
                        & (subset["flow"] == flow)
                        & (subset["category"] == category),
                        "value_eur",
                    ].sum()
                )
                top = (
                    countries.loc[
                        (countries["flow"] == flow)
                        & (countries["category"] == category)
                    ]
                    .groupby(["partner_code", "country_name"], as_index=False)["value_eur"]
                    .sum()
                    .sort_values("value_eur", ascending=False)
                    .head(3)
                )
                detail = ", ".join(
                    f"{row.country_name} €{row.value_eur / 1e9:.2f}bn ({row.value_eur / denominator * 100:.1f}%)"
                    for row in top.itertuples()
                )
                print(f"{flow} {category}: {detail}")


def main() -> None:
    data = fetch()
    rankings(data, [2025], "2025")
    rankings(data, list(range(2017, 2026)), "2017–2025 cumulative")


if __name__ == "__main__":
    main()
