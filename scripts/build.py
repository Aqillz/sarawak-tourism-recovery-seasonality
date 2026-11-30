"""Normalize reported arrivals, reconcile source totals and publish SQLite exports."""

import json
import sqlite3
from calendar import month_abbr
from contextlib import closing
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
PROCESSED = DATA / "processed"
MONTHS = {name: month for month, name in enumerate(month_abbr) if month}
SUBTOTALS = {"ASIA", "SOUTHEAST ASIA", "EAST ASIA", "SOUTH ASIA", "OTHERS - ASIA",
             "OCEANIA", "EUROPE", "AMERICAS"}
EXPORTS = {
    "monthly_metrics": "level, segment, arrival_date",
    "period_metrics": "level, segment, year",
    "market_recovery": "first_recovered_year, country",
    "seasonality": "level, segment, month",
}


def load_report(period, mapping):
    year = int(period[:4])
    cutoff = int(period[5:]) if "-" in period else 12
    wide = pd.read_csv(DATA / "raw" / f"mtcp-{period}.csv")
    wide = wide.loc[~wide.source_label.isin(SUBTOTALS)].merge(
        mapping, on="source_label", how="left", validate="one_to_one"
    )
    if wide.country.isna().any():
        raise ValueError(f"Unmapped rows in {period}: {wide.loc[wide.country.isna(), 'source_label'].tolist()}")
    months = list(MONTHS)[:cutoff]
    unreported = list(MONTHS)[cutoff:]
    if unreported and wide[unreported].fillna(0).ne(0).any().any():
        raise ValueError(f"{period} contains figures after its configured cutoff")
    wide["monthly_sum"] = wide[months].sum(axis=1, min_count=cutoff)
    if wide.monthly_sum.isna().any() or wide.country.duplicated().any():
        raise ValueError(f"Missing monthly count or duplicate market in {period}")
    long = wide.melt(
        id_vars=["source_label", "country", "region", "kind"],
        value_vars=months,
        var_name="month",
        value_name="visitors",
    )
    long["year"] = year
    long["month"] = long.month.map(MONTHS)
    long["arrival_date"] = pd.to_datetime(
        {"year": long.year, "month": long.month, "day": 1}
    ).dt.strftime("%Y-%m-%d")
    long["source_period"] = period
    return wide, long


def reconciliation(period, wide, long):
    audit = []

    def check(metric, label, month, derived, reported):
        audit.append([period, month, metric, label, int(derived), int(reported), int(derived - reported)])

    for row in wide.itertuples():
        check("sum of displayed months", row.country, "", row.monthly_sum, row.published_total)
    for month, rows in long.groupby("month"):
        official = rows.loc[rows.kind.eq("total")].set_index("country").visitors
        check("sum of international detail", "International", month,
              rows.loc[rows.kind.isin(["market", "group"]), "visitors"].sum(), official["International"])
        check("sum of domestic detail", "Domestic", month,
              rows.loc[rows.kind.eq("domestic"), "visitors"].sum(), official["Domestic"])
        check("sum of international and domestic totals", "All arrivals", month,
              official["International"] + official["Domestic"], official["All arrivals"])
    return audit


def main():
    sources = json.loads((DATA / "sources.json").read_text(encoding="utf-8"))
    mapping = pd.read_csv(DATA / "markets.csv")
    snapshots = {}
    for period in sorted(sources):
        year = int(period[:4])
        if year in snapshots:
            raise ValueError(f"Register only the latest cumulative report for {year}")
        snapshots[year] = period

    tables = []
    audits = []
    for period in snapshots.values():
        wide, long = load_report(period, mapping)
        tables.append(long)
        audits.extend(reconciliation(period, wide, long))
    arrivals = pd.concat(tables, ignore_index=True)
    columns = ["arrival_date", "year", "month", "country", "region",
               "kind", "visitors", "source_label", "source_period"]
    arrivals = arrivals[columns].sort_values(["arrival_date", "country"])
    audit = pd.DataFrame(audits, columns=["source_period", "month", "check", "series",
                                          "derived", "published", "difference"])

    PROCESSED.mkdir(exist_ok=True)
    database = PROCESSED / "arrivals.sqlite"
    staging = database.with_suffix(".sqlite.tmp")
    staging.unlink(missing_ok=True)
    try:
        with closing(sqlite3.connect(staging)) as connection:
            with connection:
                connection.executescript((ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))
                connection.executemany("INSERT INTO arrivals VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                       arrivals.itertuples(index=False, name=None))
            exports = {
                name: pd.read_sql_query(f"SELECT * FROM {name} ORDER BY {order}", connection)
                for name, order in EXPORTS.items()
            }
        staging.replace(database)
    finally:
        staging.unlink(missing_ok=True)

    arrivals.to_csv(PROCESSED / "cleaned_tourism.csv", index=False, lineterminator="\n")
    audit.to_csv(PROCESSED / "source_checks.csv", index=False, lineterminator="\n")
    for name, table in exports.items():
        table.to_csv(PROCESSED / f"{name}.csv", index=False, float_format="%.8f", lineterminator="\n")
    print(f"Saved {len(arrivals):,} rows through {arrivals.arrival_date.max()[:7]}")
    print(f"Source reconciliation flagged {audit.difference.ne(0).sum()} of {len(audit)} checks")


if __name__ == "__main__":
    main()
