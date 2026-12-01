# Sarawak Tourism Recovery & Seasonality

Monthly arrivals to Sarawak by reported nationality from January 2018 through October 2026. The analysis compares recovery with 2019, distinguishes early recoveries from current strength, and identifies seasonal peaks for hotel staffing and marketing.

## Findings

| Question | Result |
| --- | --- |
| Which markets recovered first? | Among named markets with at least 1,000 arrivals in full-year 2019, seven first reached their full-year baseline in **2023**. They were Australia, Brunei, Germany, Indonesia, Pakistan, Singapore and Taiwan. Singapore reached 129.8% and Indonesia reached 126.0% that year. Hong Kong crossed in 2022 from a base of 158 arrivals, which puts it below the headline threshold. |
| Which markets are strongest now? | In January–October 2026, **China** reached 282.1% of its 2019 volume and grew 58.6% YoY to 93,308 arrivals. Bangladesh reached 276.0% on 4,618 arrivals. **Brunei and Indonesia** together accounted for 82.7% of international arrivals in the period. |
| How far has Sarawak recovered? | January–October 2026 recorded **3,942,809** arrivals, 104.8% of the same months in 2019 and 1.8% lower YoY. International arrivals reached 130.4% of their 2019 comparison and domestic arrivals reached 83.7%. |
| When should hotels plan for peaks? | Across 2023–2025, **December** averaged 506,179 arrivals, 32.7% above a typical month. It led in all three years. April and August were smaller statewide peaks at 5.5% and 3.8% above typical. December also led for Brunei and Indonesia. China peaked in August and ran almost as high in July. |

Plan December staffing around the statewide peak, and use July–August for China-focused campaigns. Entry-point arrivals include day trips and repeat border crossings. Use hotel bookings and occupancy to translate the seasonal pattern into staffing levels.

## Dashboards

- [Live interactive dashboard](https://sarawak-tourism-recovery.streamlit.app/) on Streamlit Community Cloud.
- [Excel dashboard](outputs/sarawak-tourism/Sarawak%20Tourism%20Dashboard.xlsx) with three analysis tabs, editable charts and the source figures used in the workbook.
- [Dashboard PDF](outputs/sarawak-tourism/Sarawak%20Tourism%20Dashboard.pdf) for a quick review.
- [60-second dashboard walkthrough](outputs/sarawak-tourism/Sarawak%20Tourism%20Walkthrough.gif) covering the overview, market comparisons and heatmap.
- [Interactive Streamlit app source](app.py) with reporting-year, market-region and volume controls, monthly CSV download, recovery ranking, growth scatter and seasonality heatmap.

## Run locally

Use Python 3.12 or 3.14. The dashboard starts from the tracked SQL exports.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Rebuild the SQLite database and run the snapshot checks.

```sh
python scripts/build.py
python scripts/verify.py
```

## Data and method

```mermaid
flowchart LR
    A[Official ministry reports] --> B[Wide source CSVs]
    B --> C[Pandas unpivot and market mapping]
    C --> D[SQLite arrivals table]
    D --> E[SQL metrics and CSV exports]
    E --> F[Streamlit]
    E --> G[Excel and PDF]
```

- [Source register](data/sources.json) lists the specific ministry reports. [Wide CSVs](data/raw/) preserve the original labels, figures, totals and published placeholders. [PDF checksums](data/raw/pdf_sha256.json) identify the report editions. Counts come from the [Sarawak Ministry of Tourism, Creative Industry and Performing Arts](https://mtcp.sarawak.gov.my/web/subpage/webpage_view/258), which credits the Immigration Department of Malaysia (Sarawak) in recent reports.
- [Market mapping](data/markets.csv) standardizes names and records whether each row is a named market, a grouped origin, a domestic origin or a reported total. Brunei, Indonesia, Singapore and China are shown separately. Regional subtotals in the source are excluded when constructing regions to avoid counting an arrival twice. Statewide, international and domestic views use the official total rows.
- [SQLite views](sql/schema.sql) use `LAG` within a calendar month to compute YoY growth and join to the same calendar month in 2019 for recovery. Period results divide the sum of current counts by the sum of comparable counts. An index of 100 indicates a return to the 2019 volume. The 2026 period covers January–October in the current year, prior year and baseline. November and December placeholders remain only in the raw CSV.
- A comparison stays blank when a baseline is missing, the denominator is zero, or the members of a region changed. For example, Vietnam has its own line from 2024 and lacks a separate 2019 baseline. The old “Arabs” and newer “Middle East” labels remain separate because the reports do not establish equivalent definitions.
- First recovery is the earliest complete year from 2022 onward with at least 100% of full-year 2019 volume. The current recovery ranking defaults to 1,000 arrivals in the comparable 2019 period. The growth chart's default minimum uses the comparable prior-year count. The full market table includes low-volume markets and marks unavailable comparisons.
- Seasonality divides a calendar month's average arrivals in complete years from 2023 onward by the average across the twelve calendar months for that series. Markets and regions need consistent full coverage across the seasonality window. Festival dates can inform campaign timing. The arrival series alone does not estimate an event's impact.
- [Source reconciliation](data/processed/source_checks.csv) compares source month sums with published period totals and validates the monthly international, domestic and combined totals. The October 2026 snapshot passes all 618 checks.

## Refresh and deployment

To extract the official report tables again, install `requirements-etl.txt` and run `python scripts/acquire.py --fetch`. For a newer release, replace the relevant year’s entry in `data/sources.json` with the latest cumulative report. Use `YYYY-MM` for a partial year and `YYYY` for a complete year. Review new market labels, run the build, inspect the reconciliation, and update the dated verification anchors and dashboard snapshots.

For Streamlit Community Cloud, select this repository, its default branch and `app.py` as the entry point. Use Python 3.14 to match the hosted dashboard. The app reads the tracked CSVs at startup. [Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
