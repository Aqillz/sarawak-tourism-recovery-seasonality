"""Check the published snapshot, SQL comparison windows and Streamlit filters."""

import math
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"


def check_sql():
    with closing(sqlite3.connect(DATA / "arrivals.sqlite")) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        anchor = db.execute("""
            SELECT visitors, prior_visitors, baseline_visitors, last_month, recovery_pct
            FROM period_metrics
            WHERE level = 'Reported total' AND segment = 'All arrivals' AND year = 2026
        """).fetchone()
        assert anchor[:4] == (3942809, 4013881, 3763006, 10), anchor
        assert math.isclose(anchor[4], 104.77817468268721)
        assert db.execute("SELECT COUNT(*) FROM arrivals WHERE year = 2026 AND month > 10").fetchone() == (0,)
        assert db.execute("""
            SELECT baseline_visitors, recovery_pct FROM period_metrics
            WHERE level = 'Market' AND segment = 'Vietnam' AND year = 2026
        """).fetchone() == (None, None)
        assert db.execute("""
            SELECT prior_visitors, baseline_visitors FROM period_metrics
            WHERE level = 'Region' AND segment = 'Other Southeast Asia' AND year = 2024
        """).fetchone() == (None, None)
        peak = db.execute("""
            SELECT month, avg_visitors, year_count FROM seasonality
            WHERE level = 'Reported total' AND segment = 'All arrivals'
            ORDER BY seasonality_index DESC LIMIT 1
        """).fetchone()
        assert peak[0] == 12 and math.isclose(peak[1], 506179.3333333333) and peak[2] == 3
    audit = pd.read_csv(DATA / "source_checks.csv")
    assert len(audit) == 618 and audit.difference.eq(0).all()


def check_app():
    app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=30)
    assert not app.exception
    assert [metric.value for metric in app.metric] == ["3,942,809", "104.8%", "China"]
    app.selectbox[1].select("China").run(timeout=30)
    assert not app.exception
    assert [metric.value for metric in app.metric] == ["93,308", "282.1%", "China"]
    app.selectbox[0].select(2018)
    app.selectbox[1].select("Other Southeast Asia")
    app.run(timeout=30)
    assert not app.exception
    assert [metric.value for metric in app.metric] == ["70,536", "92.9%", "Unavailable"]


if __name__ == "__main__":
    check_sql()
    check_app()
    print("SQL snapshot, source reconciliations and Streamlit filters passed.")
