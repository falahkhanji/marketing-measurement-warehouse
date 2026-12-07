"""Smoke test for the dashboard: it renders without errors and shows the reconciled ratio.

Needs a built warehouse (warehouse/analytics.duckdb). Run: python -m pytest dashboard -q
"""

from pathlib import Path
import sys

from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import queries as q  # noqa: E402

APP = str(Path(__file__).resolve().parent / "app.py")


def test_app_renders_without_exceptions():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    labels = [m.label for m in at.metric]
    assert "Over-reporting ratio" in labels


def test_headline_ratio_matches_warehouse():
    at = AppTest.from_file(APP, default_timeout=60).run()
    ratio = next(m.value for m in at.metric if m.label == "Over-reporting ratio")
    con = q.connect()
    claimed, verified = con.execute(
        """
        select sum(platform_reported_web_purchases), sum(verified_web_orders)
        from marts.fct_channel_reconciliation where web_spend_aed > 0
        """
    ).fetchone()
    assert ratio == f"{float(claimed) / verified:.3f}"
