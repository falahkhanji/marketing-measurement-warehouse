"""SQL behind the dashboard. Reads the marts read-only.

Metric definitions follow models/marts/_semantic_layer.yml so the numbers match MetricFlow:
platform ROAS and verified ROAS divide by web campaign spend, the over-reporting ratio is
platform-reported web purchases over Stripe-verified web orders, and CAC is all spend over
verified new customers. All data is SYNTHETIC.
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "warehouse" / "analytics.duckdb"
# Parquet copy of the marts the dashboard reads, for hosts with no dbt build (Streamlit
# Community Cloud). Regenerate with: python scripts/export_dashboard_snapshot.py
SNAPSHOT_DIR = Path(__file__).resolve().parent / "snapshot"
SNAPSHOT_TABLES = (
    "fct_channel_reconciliation",
    "fct_orders",
    "fct_ad_spend_daily",
    "fct_platform_reported_conversions",
    "dim_channel",
    "dim_campaign",
)

PAID = ("google_ads", "meta_ads", "apple_search_ads")


def connect(path: str | os.PathLike | None = None) -> duckdb.DuckDBPyConnection:
    """The built warehouse if there is one, else the committed Parquet snapshot of the marts.

    MMW_SOURCE=snapshot forces the snapshot (used in CI to test the hosted path).
    """
    db = Path(path or os.environ.get("MMW_DUCKDB_PATH", DEFAULT_DB))
    if db.exists() and os.environ.get("MMW_SOURCE") != "snapshot":
        return duckdb.connect(str(db), read_only=True)
    if all((SNAPSHOT_DIR / f"{t}.parquet").exists() for t in SNAPSHOT_TABLES):
        return connect_snapshot()
    raise FileNotFoundError(
        f"{db} not found and no snapshot in {SNAPSHOT_DIR}. Build the warehouse first: "
        "python generator/generate.py, python load/duckdb/load_raw.py, dbt deps, dbt build."
    )


def connect_snapshot() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("create schema marts")
    for t in SNAPSHOT_TABLES:
        path = (SNAPSHOT_DIR / f"{t}.parquet").as_posix()
        con.execute(f"create view marts.{t} as select * from read_parquet('{path}')")
    return con


def date_bounds(con) -> tuple[date, date]:
    lo, hi = con.execute(
        "select min(date_day), max(date_day) from marts.fct_channel_reconciliation"
    ).fetchone()
    return lo, hi


def _params(start: date, end: date, channels: list[str]) -> dict:
    return {"start": start, "end": end, "channels": channels}


def channel_summary(con, start: date, end: date, channels: list[str]) -> pd.DataFrame:
    """One row per channel with spend, claims, verified outcomes and ratios."""
    sql = """
        select
            r.channel,
            c.channel_name,
            c.is_paid,
            sum(r.spend_aed)                          as spend_aed,
            sum(r.web_spend_aed)                      as web_spend_aed,
            sum(r.platform_reported_web_purchases)    as claimed_web_purchases,
            sum(r.verified_web_orders)                as verified_web_orders,
            sum(r.platform_reported_web_revenue_aed)  as claimed_web_revenue_aed,
            sum(r.verified_web_net_revenue_aed)       as verified_web_revenue_aed,
            sum(r.verified_orders)                    as verified_orders,
            sum(r.verified_app_orders)                as verified_app_orders,
            sum(r.verified_net_revenue_aed)           as verified_net_revenue_aed,
            sum(r.verified_new_customers)             as verified_new_customers,
            sum(r.platform_reported_installs)         as claimed_installs,
            sum(r.appsflyer_attributed_installs)      as appsflyer_installs
        from marts.fct_channel_reconciliation r
        join marts.dim_channel c using (channel)
        where r.date_day between $start and $end
          and list_contains($channels, r.channel)
        group by all
        order by spend_aed desc, verified_orders desc
    """
    df = con.execute(sql, _params(start, end, channels)).fetchdf()
    num = df.select_dtypes("number").columns
    df[num] = df[num].astype(float)
    df["over_reporting_ratio"] = _div(df.claimed_web_purchases, df.verified_web_orders)
    df["platform_roas"] = _div(df.claimed_web_revenue_aed, df.web_spend_aed)
    df["verified_roas"] = _div(df.verified_web_revenue_aed, df.web_spend_aed)
    df["cac_aed"] = _div(df.spend_aed, df.verified_new_customers)
    # Ratios only mean something for paid channels with web campaigns.
    web = df.web_spend_aed > 0
    for col in ("over_reporting_ratio", "platform_roas", "verified_roas"):
        df[col] = df[col].where(web)
    df["cac_aed"] = df["cac_aed"].where(df.is_paid)
    return df


def weekly_reconciliation(con, start: date, end: date, channels: list[str]) -> pd.DataFrame:
    """Weekly claims vs verified web orders for the paid web channels."""
    sql = """
        select
            date_trunc('week', r.date_day)::date      as week,
            r.channel,
            sum(r.spend_aed)                          as spend_aed,
            sum(r.web_spend_aed)                      as web_spend_aed,
            sum(r.platform_reported_web_purchases)    as claimed_web_purchases,
            sum(r.verified_web_orders)                as verified_web_orders,
            sum(r.platform_reported_web_revenue_aed)  as claimed_web_revenue_aed,
            sum(r.verified_web_net_revenue_aed)       as verified_web_revenue_aed
        from marts.fct_channel_reconciliation r
        where r.date_day between $start and $end
          and list_contains($channels, r.channel)
          and r.channel in ('google_ads', 'meta_ads')
        group by all
        -- complete weeks only: a partial week has too few orders for a stable ratio
        having count(distinct r.date_day) = 7
        order by week, channel
    """
    df = con.execute(sql, _params(start, end, channels)).fetchdf()
    num = df.select_dtypes("number").columns
    df[num] = df[num].astype(float)
    df["over_reporting_ratio"] = _div(df.claimed_web_purchases, df.verified_web_orders)
    df["platform_roas"] = _div(df.claimed_web_revenue_aed, df.web_spend_aed)
    df["verified_roas"] = _div(df.verified_web_revenue_aed, df.web_spend_aed)
    return df


def weekly_spend(con, start: date, end: date, channels: list[str]) -> pd.DataFrame:
    sql = """
        select date_trunc('week', date_day)::date as week, channel, sum(spend_aed) as spend_aed
        from marts.fct_channel_reconciliation
        where date_day between $start and $end
          and list_contains($channels, channel)
          and channel in ('google_ads', 'meta_ads', 'apple_search_ads')
        group by all
        order by week, channel
    """
    df = con.execute(sql, _params(start, end, channels)).fetchdf()
    df["spend_aed"] = df["spend_aed"].astype(float)
    return df


def match_methods(con, start: date, end: date, channels: list[str]) -> pd.DataFrame:
    """Which evidence decided each order's channel (audit trail of the attribution rule)."""
    sql = """
        select channel, match_method, count(*) as orders
        from marts.fct_orders
        where order_date between $start and $end
          and list_contains($channels, channel)
        group by all
        order by channel, orders desc
    """
    return con.execute(sql, _params(start, end, channels)).fetchdf()


def campaigns(con, start: date, end: date, channels: list[str]) -> pd.DataFrame:
    """Per campaign: spend, platform claims and Stripe-verified orders and revenue."""
    sql = """
        with spend as (
            select platform as channel, campaign_id,
                   any_value(campaign_objective) as objective,
                   sum(spend_aed) as spend_aed, sum(clicks) as clicks
            from marts.fct_ad_spend_daily
            where date_day between $start and $end
            group by all
        ),
        claims as (
            select campaign_id,
                   sum(platform_reported_purchases) as claimed_purchases,
                   sum(platform_reported_purchase_value_aed) as claimed_revenue_aed,
                   sum(platform_reported_installs) as claimed_installs
            from marts.fct_platform_reported_conversions
            where date_day between $start and $end
            group by all
        ),
        verified as (
            select campaign_id, count(*) as verified_orders,
                   sum(net_amount_aed) as verified_revenue_aed
            from marts.fct_orders
            where order_date between $start and $end and campaign_id is not null
            group by all
        ),
        names as (
            select campaign_id, platform, campaign_name, campaign_objective
            from marts.dim_campaign where is_current_name
        )
        -- full outer joins: a campaign paused in the range can still have claims or orders
        select coalesce(s.channel, n.platform) as channel,
               coalesce(s.campaign_id, c.campaign_id, v.campaign_id) as campaign_id,
               n.campaign_name,
               coalesce(s.objective, n.campaign_objective) as objective,
               coalesce(s.spend_aed, 0) as spend_aed,
               coalesce(s.clicks, 0) as clicks,
               coalesce(c.claimed_purchases, 0) as claimed_purchases,
               coalesce(c.claimed_revenue_aed, 0) as claimed_revenue_aed,
               coalesce(v.verified_orders, 0) as verified_orders,
               coalesce(v.verified_revenue_aed, 0) as verified_revenue_aed
        from spend s
        full outer join claims c on c.campaign_id = s.campaign_id
        full outer join verified v on v.campaign_id = coalesce(s.campaign_id, c.campaign_id)
        left join names n on n.campaign_id = coalesce(s.campaign_id, c.campaign_id, v.campaign_id)
        where list_contains($channels, coalesce(s.channel, n.platform))
        order by spend_aed desc
    """
    df = con.execute(sql, _params(start, end, channels)).fetchdf()
    num = df.select_dtypes("number").columns
    df[num] = df[num].astype(float)
    # App campaigns report installs, not purchases, so they have no platform ROAS.
    df["platform_roas"] = _div(df.claimed_revenue_aed.where(df.objective == "web"), df.spend_aed)
    df["verified_roas"] = _div(df.verified_revenue_aed, df.spend_aed)
    return df


def _div(a: pd.Series, b: pd.Series) -> pd.Series:
    return (a / b.where(b != 0)).astype(float)
