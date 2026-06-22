# EU vehicle trade by powertrain

This repository downloads and visualises the value of EU27 extra-EU passenger-car trade by powertrain and partner. It covers annual imports and exports from 2017 to 2025 using Eurostat Comext dataset `DS-045409`.

The committed dataset and figures were refreshed on 22 June 2026. Values are nominal current euros.

## Headline coverage

- Reporter: `EU27_2020`
- Flows: imports (`1`) and exports (`2`)
- Named partners: China, Turkey, Japan, South Korea, United States, United Kingdom and Switzerland
- Other: total extra-EU trade minus those seven named partners
- Years: 2017–2025
- Measure: value in euros

The analysis begins in 2017 because the current HS6 headings separately identify non-plug-in hybrids, plug-in hybrids and battery-electric vehicles from that year.

## Product classification

| Analytical category | HS6 codes | Description |
|---|---|---|
| ICE | 870321, 870322, 870323, 870324, 870331, 870332, 870333 | Spark-ignition and compression-ignition vehicles |
| HEV | 870340, 870350 | Non-plug-in hybrid vehicles |
| PHEV | 870360, 870370 | Plug-in hybrid vehicles |
| BEV | 870380 | Battery-electric vehicles |

HEV remains a distinct category in the stored data. The figures combine HEV with ICE and label the result **ICE incl. HEV**, producing the three displayed categories ICE, PHEV and BEV.

The download also retrieves control headings `870310`, `870390` and the complete HS4 heading `8703`. The validation requires the classified HS6 products plus those controls to reconcile exactly to HS4 `8703`.

## Repository structure

```text
src/                 Eurostat download and data-cleaning pipeline
scripts/             Plotting, partner analysis and validation
data/processed/      Committed tidy and plot-ready CSV files
figures/             Current publication figures in PNG and PDF
work/                Ignored scratch files and previews
outputs/             Ignored superseded outputs from development
```

## Reproduce the analysis

Create an environment and install the Python dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

Refresh the Eurostat data, validate it and regenerate every figure:

```bash
make data
make validate
make figures
```

`make data` contacts the Eurostat API and replaces the CSV files under `data/processed/`. To inspect the leading country markets using all available bilateral partners, run:

```bash
make analysis
```

## Outputs

- `figures/partner_matrix`: rows are BEV, PHEV and ICE including HEV; colours identify partners.
- `figures/country_matrix`: rows are partners; colours identify powertrains.
- `figures/trade_totals`: total imports, exports and net exports by powertrain.
- `figures/year_comparison`: imports and exports in 2017 and 2025.

## Interpretation notes

- Trade is measured by value, not vehicle count.
- Values are not adjusted for inflation or exchange-rate movements.
- The trade data describe associations and timing; they do not by themselves identify causal effects of tariffs, regulation or changes in demand.
- The residual Other category is calculated separately for every year, flow and HS6 product.

## Source

Eurostat Comext, dataset `DS-045409`, annual EU trade since 1988 by HS2–HS4 and HS6. Data are retrieved through Eurostat's SDMX dissemination API.

