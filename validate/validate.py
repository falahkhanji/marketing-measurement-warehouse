"""Sanity checks on the SYNTHETIC Wadi & Weft dataset, run in DuckDB.

Checks that keys are unique, that the joins the warehouse depends on actually
work, and that the platform-claimed numbers in the ad exports match what the
generator's truth file says it built in.

    python validate/validate.py --data data
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import duckdb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(Path(__file__).resolve().parent.parent / "data"))
    d = Path(ap.parse_args().data)
    con = duckdb.connect()
    q = lambda sql: con.sql(sql).fetchall()
    r = lambda name, pattern, **kw: con.sql(
        f"create or replace view {name} as select * from read_csv('{d}/{pattern}', union_by_name=true, filename=true, all_varchar=false{''.join(f', {k}={v}' for k, v in kw.items())})")

    r("orders", "shop/orders.csv")
    r("customers", "shop/customers.csv")
    r("order_lines", "shop/order_lines.csv")
    r("charges", "stripe/charges.csv")
    r("payment_intents", "stripe/payment_intents.csv")
    r("refunds", "stripe/refunds.csv")
    r("installs", "appsflyer/installs.csv")
    r("inapp", "appsflyer/in_app_events.csv")
    r("gads", "google_ads/ad_report_*.csv", skip=2)
    r("click_view", "google_ads/click_view_*.csv")
    r("meta", "meta_ads/*.csv")
    r("asa", "apple_search_ads/*.csv")
    r("truth", "_truth/orders_truth.csv")
    con.sql(f"create or replace view ga4 as select * from read_json('{d}/ga4/*.ndjson.gz', format='newline_delimited')")
    summary = json.loads((d / "_truth/summary.json").read_text())

    checks = []

    def check(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    # keys
    for t, k in [("orders", "order_id"), ("customers", "customer_id"), ("charges", "id"),
                 ("payment_intents", "id"), ("refunds", "id"), ("installs", "appsflyer_id"),
                 ("click_view", "gclid"), ("order_lines", "order_line_id")]:
        n, u = q(f"select count(*), count(distinct {k}) from {t}")[0]
        check(f"{t}.{k} unique", n == u, f"{n} rows")

    # every order has exactly one successful charge whose metadata points back to it
    n = q("""select count(*) from orders o left join charges c
             on json_extract_string(c.metadata, '$.order_id') = o.order_id and c.status = 'succeeded'
             where c.id is null""")[0][0]
    check("every order has a succeeded Stripe charge", n == 0, f"{n} orders without one")

    # stripe amount equals order total in presentment currency
    n = q("""select count(*) from orders o join charges c
             on json_extract_string(c.metadata, '$.order_id') = o.order_id and c.status = 'succeeded'
             where abs(c.amount / 100.0 - o.total_presentment) > 0.01""")[0][0]
    check("charge amount = order total", n == 0, f"{n} mismatches")

    # gclid join: metadata gclids exist in the click view
    tot, hit = q("""select count(*), count(cv.gclid) from charges c
                    left join click_view cv on cv.gclid = json_extract_string(c.metadata, '$.gclid')
                    where c.status='succeeded' and json_extract_string(c.metadata, '$.gclid') is not null""")[0]
    check("metadata gclids found in click view", tot > 0 and tot == hit, f"{hit}/{tot}")

    # GA4 purchase events tie to orders
    ga_p, ga_hit = q("""select count(*), count(o.order_id) from ga4 g
                        left join orders o on o.order_id = g.ecommerce.transaction_id
                        where g.event_name = 'purchase'""")[0]
    web = summary["orders_web"]
    check("GA4 purchase transaction_id joins to orders", ga_p == ga_hit, f"{ga_hit}/{ga_p}; {web} web orders")

    # ga_client_id joins to GA4 user_pseudo_id
    tot, hit = q("""with u as (select distinct user_pseudo_id from ga4)
                    select count(*), count(u.user_pseudo_id) from charges c
                    left join u on u.user_pseudo_id = json_extract_string(c.metadata, '$.ga_client_id')
                    where c.status='succeeded' and json_extract_string(c.metadata, '$.ga_client_id') is not null""")[0]
    check("metadata ga_client_id found in GA4", tot == hit, f"{hit}/{tot}")

    # app orders join to AppsFlyer installs
    tot, hit = q("""select count(*), count(i.appsflyer_id) from charges c
                    left join installs i on i.appsflyer_id = json_extract_string(c.metadata, '$.appsflyer_id')
                    where c.status='succeeded' and json_extract_string(c.metadata, '$.appsflyer_id') is not null""")[0]
    check("metadata appsflyer_id found in installs", tot == hit and tot == summary["orders_app"], f"{hit}/{tot}")

    # built-in mess is present
    n = q("""select count(distinct "Campaign") from gads where "Campaign ID" = 20481001""")[0][0]
    check("renamed Google campaign shows two names", n == 2, f"{n} names")
    files = q("""select count(distinct filename) from meta where filename like '%(1).csv'""")[0][0]
    check("duplicate Meta export file present", files == 1)
    last = q("""select max("Day") from meta where "Campaign ID" = 120210000000103""")[0][0]
    check("paused Meta campaign stops", str(last) < summary["window"]["end"], f"last day {last}")

    # platform claims in exports reproduce the truth file (dedupe the duplicate Meta file first)
    g_conv = q("""select sum("Conversions") from gads where "Campaign type" <> 'MULTI_CHANNEL'""")[0][0]
    exp_g = summary["web_orders_claimed_by_google_observed"] * (1 + summary["google_modelled_uplift"])
    check("Google claimed web conversions = truth x (1 + modelled uplift)", abs(g_conv - exp_g) < 1.0,
          f"export {g_conv:.1f} vs truth {exp_g:.1f}")
    m_conv = q("""select sum("Purchases") from (select distinct * exclude (filename) from meta)""")[0][0]
    check("Meta claimed purchases = truth (after removing duplicate file)",
          m_conv == summary["web_orders_claimed_by_meta"], f"export {m_conv} vs truth {summary['web_orders_claimed_by_meta']}")
    m_dup = q("""select sum("Purchases") from meta""")[0][0]
    check("duplicate file inflates Meta if not removed", m_dup > m_conv, f"{m_dup} with duplicate")

    # spend reconciles to truth
    g_cost = q("""select sum("Cost") from gads""")[0][0]
    check("Google spend = truth", abs(g_cost - summary["spend_by_platform_account_ccy"]["google_ads"]) < 1)
    m_cost = q("""select sum("Amount spent (USD)") from (select distinct * exclude (filename) from meta)""")[0][0]
    check("Meta spend = truth", abs(m_cost - summary["spend_by_platform_account_ccy"]["meta_ads"]) < 1)

    # Meta dates are in Los Angeles time, so the first export starts the day before the window
    first = q("""select min("Day") from meta""")[0][0]
    check("Meta account-timezone dates spill outside the Dubai window", str(first) < summary["window"]["start"], f"first day {first}")

    rows = {t: q(f"select count(*) from {t}")[0][0] for t in
            ["orders", "order_lines", "customers", "charges", "payment_intents", "refunds", "installs", "inapp",
             "gads", "click_view", "meta", "asa", "ga4"]}

    w = max(len(c[0]) for c in checks)
    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name.ljust(w)}  {detail}")
    print("\nrow counts:", json.dumps(rows))
    print("total raw rows:", sum(rows.values()))
    failed = [c for c in checks if not c[1]]
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
