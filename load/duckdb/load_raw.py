"""Load the SYNTHETIC Wadi & Weft files into a local DuckDB "raw" database.

This is the no-cloud stand-in for load/snowflake/02_load_raw.sql. It creates the
same schemas, tables and columns, so the dbt sources are identical on DuckDB
and Snowflake. Every raw table keeps _file, _line and _loaded_at, the way
Fivetran's file connectors land files, so staging can de-duplicate the
repeated Meta export.

_line is the 1-based data row number within its file (header and title rows
not counted). Files are read one at a time with a single thread, so row order
follows the file.

    python generator/generate.py
    python load/duckdb/load_raw.py            # writes warehouse/raw.duckdb

data/_truth is never loaded: it is for tests only.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]

# schema.table -> (glob under data/, typed DDL, read_csv options or "ndjson")
# Column order matters for the positional exports (Google Ads, Meta, Apple Search Ads).
TABLES: dict[str, tuple[str, str, dict | str]] = {
    "shop.customers": ("shop/customers.csv", """customer_id bigint, created_at timestamptz, email_sha256 varchar,
        country_code varchar, city varchar, signup_platform varchar, accepts_marketing boolean""", {}),
    "shop.products": ("shop/products.csv", """product_id bigint, sku varchar, title varchar, category varchar,
        price_aed decimal(10,2)""", {}),
    "shop.orders": ("shop/orders.csv", """order_id varchar, order_number bigint, customer_id bigint, created_at timestamptz,
        source_platform varchar, country_code varchar, currency varchar, subtotal_aed decimal(12,2), discount_aed decimal(12,2),
        shipping_aed decimal(12,2), tax_aed decimal(12,2), total_aed decimal(12,2), total_presentment decimal(12,2),
        financial_status varchar, landing_utm_source varchar, landing_utm_medium varchar, landing_utm_campaign varchar""", {}),
    "shop.order_lines": ("shop/order_lines.csv", """order_line_id varchar, order_id varchar, product_id bigint, sku varchar,
        quantity bigint, unit_price_aed decimal(10,2)""", {}),
    "stripe.customers": ("stripe/customers.csv", """id varchar, created bigint, email varchar, address_country varchar,
        metadata json""", {}),
    "stripe.payment_intents": ("stripe/payment_intents.csv", """id varchar, created bigint, amount bigint, currency varchar,
        customer varchar, status varchar, metadata json""", {}),
    "stripe.charges": ("stripe/charges.csv", """id varchar, payment_intent varchar, created bigint, amount bigint,
        amount_refunded bigint, currency varchar, customer varchar, status varchar, paid boolean, failure_code varchar,
        billing_country varchar, metadata json""", {}),
    "stripe.refunds": ("stripe/refunds.csv", """id varchar, charge varchar, payment_intent varchar, amount bigint,
        currency varchar, created bigint, status varchar, reason varchar""", {}),
    "stripe.disputes": ("stripe/disputes.csv", """id varchar, charge varchar, payment_intent varchar, amount bigint,
        currency varchar, created bigint, reason varchar, status varchar""", {}),
    "appsflyer.installs": ("appsflyer/installs.csv", """appsflyer_id varchar, install_time timestamp, attributed_touch_type varchar,
        attributed_touch_time timestamp, media_source varchar, channel varchar, campaign varchar, campaign_id varchar,
        adset varchar, adset_id varchar, ad_id varchar, platform varchar, country_code varchar, app_id varchar,
        is_retargeting boolean, customer_user_id varchar""", {}),
    "appsflyer.in_app_events": ("appsflyer/in_app_events.csv", """appsflyer_id varchar, event_time timestamp, event_name varchar,
        event_revenue decimal(12,2), event_revenue_currency varchar, event_value json, install_time timestamp,
        media_source varchar, campaign varchar, campaign_id varchar, platform varchar, country_code varchar,
        customer_user_id varchar""", {}),
    # Google Ads UI exports: two title rows, then a header with display names. Read positionally.
    "google_ads_files.ad_report": ("google_ads/ad_report_*.csv", """day date, campaign_id varchar, campaign varchar,
        campaign_type varchar, ad_group_id varchar, ad_group varchar, ad_id varchar, currency_code varchar, impr bigint,
        clicks bigint, cost decimal(14,2), conversions decimal(12,2), conv_value decimal(14,2)""", {"skip": 3, "header": False}),
    "google_ads_files.click_view": ("google_ads/click_view_*.csv", """gclid varchar, click_date date,
        click_timestamp_account_tz timestamptz, campaign_id varchar, ad_group_id varchar, ad_id varchar, device varchar""", {}),
    "meta_ads_files.ads_export": ("meta_ads/*.csv", """reporting_starts date, reporting_ends date, day date, campaign_name varchar,
        campaign_id varchar, ad_set_name varchar, ad_set_id varchar, ad_name varchar, ad_id varchar, currency varchar,
        amount_spent_usd decimal(14,2), impressions bigint, link_clicks bigint, purchases bigint,
        purchases_conversion_value decimal(14,2), app_installs bigint, attribution_setting varchar""", {"skip": 1, "header": False}),
    "apple_search_ads_files.campaign_report": ("apple_search_ads/*.csv", """date date, campaign_id varchar, campaign_name varchar,
        ad_group_id varchar, ad_group_name varchar, currency varchar, spend decimal(14,2), impressions bigint, taps bigint,
        installs bigint""", {"skip": 1, "header": False}),
    # GA4 BigQuery export: one JSON document per event, like Snowflake's single VARIANT column.
    "ga4.events": ("ga4/events_*.ndjson.gz", "event json", "ndjson"),
}

META_COLS = "_file varchar, _line bigint, _loaded_at timestamptz default current_timestamp"


def column_names(ddl: str) -> list[str]:
    # split on commas outside parentheses, so decimal(12,2) stays whole
    return [c.strip().split()[0] for c in re.split(r",(?![^()]*\))", ddl) if c.strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--db", default=str(ROOT / "warehouse" / "raw.duckdb"))
    args = ap.parse_args()
    data, db = Path(args.data), Path(args.db)
    db.parent.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(db))
    con.execute("set threads = 1")  # keep file row order for _line
    con.execute("set preserve_insertion_order = true")
    totals = {}
    for fq, (pattern, ddl, opts) in TABLES.items():
        schema, _ = fq.split(".")
        con.execute(f"create schema if not exists {schema}")
        con.execute(f"create or replace table {fq} ({ddl}, {META_COLS})")
        cols = column_names(ddl)
        files = sorted(data.glob(pattern))
        if not files:
            raise SystemExit(f"no files for {fq} ({data}/{pattern}): run generator/generate.py first")
        for f in files:
            rel = f.relative_to(data).as_posix()
            if opts == "ndjson":
                src = f"read_json_objects('{f}', format='newline_delimited')"
                select = "json as event"
            else:
                o = {"all_varchar": True, **opts}
                if o.get("header") is False:
                    o["names"] = cols
                opt_sql = ", ".join(f"{k} = {repr(v) if not isinstance(v, bool) else str(v).lower()}"
                                    for k, v in o.items())
                src = f"read_csv('{f}', {opt_sql})"
                # empty strings land as NULL, like Snowflake's empty_field_as_null
                select = ", ".join(f"nullif(\"{c}\", '') as {c}" for c in cols)
            con.execute(f"""insert into {fq} by name
                select {select}, '{rel}' as _file, row_number() over () as _line from {src}""")
        totals[fq] = con.execute(f"select count(*) from {fq}").fetchone()[0]

    width = max(map(len, totals))
    for t, n in totals.items():
        print(f"{t:<{width}}  {n:>8,}")
    print(f"{'total':<{width}}  {sum(totals.values()):>8,}")
    con.close()


if __name__ == "__main__":
    main()
