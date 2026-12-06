"""Load the SYNTHETIC Wadi & Weft files into BigQuery with the bq CLI.

Works in the BigQuery sandbox (load jobs are free there; DML isn't, which is
why _file and _line are added here in Python instead of with an INSERT).
Column names are snake_cased the way Fivetran's file connectors name them,
so the same dbt sources work on Snowflake, BigQuery and DuckDB.

    python load/bigquery/load.py --project <gcp-project> [--location EU] [--dry-run]

Sandbox note: tables expire after 60 days; re-run this script before a demo.
Not yet run against a live BigQuery project.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"

# (dataset, table, glob, rows to skip before the header, json columns)
TABLES = [
    ("raw_shop", "customers", "shop/customers.csv", 0, []),
    ("raw_shop", "products", "shop/products.csv", 0, []),
    ("raw_shop", "orders", "shop/orders.csv", 0, []),
    ("raw_shop", "order_lines", "shop/order_lines.csv", 0, []),
    ("raw_stripe", "customers", "stripe/customers.csv", 0, ["metadata"]),
    ("raw_stripe", "payment_intents", "stripe/payment_intents.csv", 0, ["metadata"]),
    ("raw_stripe", "charges", "stripe/charges.csv", 0, ["metadata"]),
    ("raw_stripe", "refunds", "stripe/refunds.csv", 0, []),
    ("raw_stripe", "disputes", "stripe/disputes.csv", 0, []),
    ("raw_appsflyer", "installs", "appsflyer/installs.csv", 0, []),
    ("raw_appsflyer", "in_app_events", "appsflyer/in_app_events.csv", 0, ["event_value"]),
    ("raw_google_ads_files", "ad_report", "google_ads/ad_report_*.csv", 2, []),
    ("raw_google_ads_files", "click_view", "google_ads/click_view_*.csv", 0, []),
    ("raw_meta_ads_files", "ads_export", "meta_ads/*.csv", 0, []),
    ("raw_apple_search_ads_files", "campaign_report", "apple_search_ads/*.csv", 0, []),
]
ID_LIKE = re.compile(r"(^id$|_id$|gclid|fbclid|^charge$|^customer$|^payment_intent$|order_number)")
NUM = re.compile(r"^-?\d+(\.\d+)?$")


def snake(name: str) -> str:
    return re.sub(r"_+", "_", re.sub(r"[^0-9a-z]+", "_", name.strip().lower())).strip("_")


def convert(path: Path, skip: int, json_cols: list[str], out) -> int:
    n = 0
    with path.open(encoding="utf-8") as f:
        for _ in range(skip):
            f.readline()
        for i, row in enumerate(csv.DictReader(f), start=1):
            rec = {}
            for k, v in row.items():
                key = snake(k)
                if v == "":
                    v = None
                elif key in json_cols:
                    v = v  # kept as a JSON string; staging parses it with JSON functions
                elif v in ("True", "False"):
                    v = v == "True"
                elif NUM.match(v) and not ID_LIKE.search(key):
                    v = float(v) if "." in v else int(v)
                rec[key] = v
            rec["_file"] = path.name
            rec["_line"] = i
            out.write(json.dumps(rec) + "\n")
            n += 1
    return n


def run(cmd: list[str], dry: bool):
    print("$", " ".join(cmd))
    if not dry:
        subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--location", default="EU")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="ww_bq_"))

    datasets = sorted({t[0] for t in TABLES} | {"raw_ga4"})
    for ds in datasets:
        run(["bq", "--location", a.location, "mk", "--force", "--dataset",
             "--description", "SYNTHETIC data for the fictional retailer Wadi & Weft", f"{a.project}:{ds}"], a.dry_run)

    for ds, table, pattern, skip, json_cols in TABLES:
        out_path = tmp / f"{ds}.{table}.ndjson"
        total = 0
        with out_path.open("w") as out:
            for p in sorted(DATA.glob(pattern)):
                total += convert(p, skip, json_cols, out)
        print(f"  {ds}.{table}: {total} rows")
        run(["bq", "--location", a.location, "load", "--replace", "--autodetect",
             "--source_format=NEWLINE_DELIMITED_JSON", f"{a.project}:{ds}.{table}", str(out_path)], a.dry_run)

    # GA4: the files already are export-shaped NDJSON; load them into one events table
    ga4 = sorted((DATA / "ga4").glob("events_*.ndjson.gz"))
    merged = tmp / "ga4_events.ndjson"
    with merged.open("w") as out:
        for p in ga4:
            with gzip.open(p, "rt") as f:
                for line in f:
                    out.write(line)
    run(["bq", "--location", a.location, "load", "--replace", "--autodetect",
         "--source_format=NEWLINE_DELIMITED_JSON", "--time_partitioning_type=DAY",
         f"{a.project}:raw_ga4.events", str(merged)], a.dry_run)
    print(f"staged files in {tmp}")


if __name__ == "__main__":
    main()
