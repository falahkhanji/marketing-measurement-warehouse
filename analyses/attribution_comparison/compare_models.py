"""Credit the same verified web orders under eight attribution models and compare the result.

SYNTHETIC data. The generator labels each order's true channel with last non-direct touch, so this
comparison shows how far the models disagree. It can't show which one is most accurate.

Run after `dbt build`, from the repo root:
    python analyses/attribution_comparison/compare_models.py \
        --markdown analyses/attribution_comparison/results.md
"""
import argparse
import os
import subprocess
import sys
from collections import Counter, defaultdict
from itertools import combinations
from math import factorial
from pathlib import Path

import duckdb
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
COMPILED = ROOT / "target" / "compiled" / "wadi_weft" / "analyses" / "attribution_comparison"
CHANNELS = ["google_ads", "meta_ads", "email", "organic_search", "organic_social", "referral", "direct"]
PAID = ["google_ads", "meta_ads"]
GOOGLE_BRAND_CAMPAIGN_ID = "20481001"  # GS_Brand_UAE, later renamed "Search | Brand | AE"
HALF_LIFE_DAYS = 7.0
WINDOW_DAYS = 30
LOOKBACKS = [7, 14, 30]  # days compared in the lookback sensitivity
MODELS = ["first touch", "last touch", "last non-direct", "linear", "time decay", "position 40/20/40",
          "markov", "shapley"]


# ---------------------------------------------------------------- credit rules: one path -> weights
def position_weights(n: int) -> list[float]:
    if n == 1:
        return [1.0]
    if n == 2:
        return [0.5, 0.5]
    return [0.4] + [0.2 / (n - 2)] * (n - 2) + [0.4]


def decay_weights(ages_days: list[float]) -> list[float]:
    raw = [2 ** (-a / HALF_LIFE_DAYS) for a in ages_days]
    return [w / sum(raw) for w in raw]


def rule_credit(model: str, path: list[tuple[str, float]]) -> dict[str, float]:
    """Channel credit for one order. `path` is (channel, days before the order), oldest first."""
    n = len(path)
    if model == "first touch":
        weights = [1.0] + [0.0] * (n - 1)
    elif model == "last touch":
        weights = [0.0] * (n - 1) + [1.0]
    elif model == "last non-direct":
        idx = [i for i, (c, _) in enumerate(path) if c != "direct"]
        pick = idx[-1] if idx else n - 1
        weights = [1.0 if i == pick else 0.0 for i in range(n)]
    elif model == "linear":
        weights = [1.0 / n] * n
    elif model == "time decay":
        weights = decay_weights([a for _, a in path])
    elif model == "position 40/20/40":
        weights = position_weights(n)
    elif model == "shapley":
        return shapley_credit(path)
    else:
        raise ValueError(model)
    credit: dict[str, float] = defaultdict(float)
    for (channel, _), w in zip(path, weights):
        credit[channel] += w
    return credit


def shapley_credit(path: list[tuple[str, float]]) -> dict[str, float]:
    """With v(S) = orders whose channels all sit inside S, the Shapley value splits each order equally
    between the distinct channels on its path. `shapley_exact` checks that by brute force."""
    players = {c for c, _ in path}
    return {c: 1.0 / len(players) for c in players}


def shapley_exact(sets: Counter) -> dict[str, float]:
    players = sorted(set().union(*sets))
    n = len(players)

    def v(s: frozenset) -> int:
        return sum(k for path_set, k in sets.items() if path_set <= s)

    out = {}
    for p in players:
        rest = [x for x in players if x != p]
        out[p] = sum(factorial(r) * factorial(n - r - 1) / factorial(n) * (v(frozenset(s) | {p}) - v(frozenset(s)))
                     for r in range(n) for s in combinations(rest, r))
    return out


# ---------------------------------------------------------------- Markov removal effect
def markov_shares(converting: list[list[str]], lost: list[list[str]]) -> tuple[dict[str, float], float]:
    """First-order removal effects, normalised to sum to 1, and the base conversion probability."""
    states = ["start"] + CHANNELS
    ix = {s: i for i, s in enumerate(states + ["conversion", "null"])}
    counts = np.zeros((len(states), len(ix)))
    for paths, end in ((converting, "conversion"), (lost, "null")):
        for path in paths:
            for a, b in zip(["start"] + path, path + [end]):
                counts[ix[a], ix[b]] += 1
    totals = counts.sum(axis=1, keepdims=True)
    probs = np.divide(counts, totals, out=np.zeros_like(counts), where=totals > 0)

    def p_conversion(removed: str | None) -> float:
        # a removed channel stops passing anyone on, which is the same as sending them to null
        p = probs.copy()
        if removed:
            p[ix[removed], :] = 0.0
        k = len(states)
        return float(np.linalg.solve(np.eye(k) - p[:, :k], p[:, ix["conversion"]])[0])

    base = p_conversion(None)
    effects = {c: 1 - p_conversion(c) / base for c in CHANNELS}
    return {c: e / sum(effects.values()) for c, e in effects.items()}, base


# ---------------------------------------------------------------- data
def load() -> tuple[list[dict], list[list[tuple]], dict[str, float], dict, tuple[set[str], float], dict]:
    dbt = Path(sys.executable).with_name("dbt")
    subprocess.run([str(dbt), "compile", "--quiet", "--select", "path:analyses/attribution_comparison"],
                   cwd=ROOT, check=True)
    con = duckdb.connect(str(ROOT / os.environ.get("WW_DUCKDB_DIR", "warehouse") / "analytics.duckdb"), read_only=True)

    missing = con.execute(
        "select count(*) from intermediate.int_orders__with_click_ids as o left join marts.fct_orders as f "
        "on f.order_id = o.order_id where o.order_platform = 'web' and f.net_amount_aed is null").fetchall()[0][0]
    if missing:
        raise SystemExit(f"{missing} web orders have no net revenue; fix fct_orders before comparing models")

    cur = con.execute((COMPILED / "order_paths.sql").read_text())
    cols = [d[0] for d in cur.description]
    orders: dict[str, dict] = {}
    for rec in (dict(zip(cols, r)) for r in cur.fetchall()):  # oldest touch first within an order
        o = orders.setdefault(rec["order_id"], {
            "ordered_at": rec["ordered_at"], "client": rec["ga_client_id"], "warehouse": rec["warehouse_channel"],
            "net": float(rec["net_amount_aed"]), "path": [], "starts": [], "campaigns": []})
        if rec["session_key"] is not None:
            age = (rec["ordered_at"] - rec["session_start_at"]).total_seconds() / 86400
            o["path"].append((rec["session_channel"], age))
            o["starts"].append(rec["session_start_at"])
            o["campaigns"].append(rec["utm_campaign"])
        else:
            o["campaigns"].append(rec["warehouse_campaign_id"])
    for o in orders.values():
        o["fallback"] = not o["path"]
        if o["fallback"]:
            o["path"] = [(o["warehouse"], 0.0)]

    seen: dict[str, list[tuple]] = defaultdict(list)  # oldest touch first within a visitor
    for visitor, _, start, channel in con.execute((COMPILED / "non_converting_paths.sql").read_text()).fetchall():
        seen[visitor].append((channel, start))
    # same shape as an order's path, with ages counted back from the visitor's last session
    lost = [[(c, (p[-1][1] - t).total_seconds() / 86400) for c, t in p] for p in seen.values()]

    spend = {c: float(s) for c, s in con.execute(
        "select channel, sum(web_spend_aed) from marts.fct_channel_reconciliation group by 1").fetchall()}
    meta = {i: (n, float(s)) for i, n, s in con.execute(
        "select campaign_id, max(campaign_name), sum(spend_aed) from marts.fct_ad_spend_daily "
        "where platform = 'meta_ads' and campaign_objective = 'web' group by 1 order by 1").fetchall()}
    brand_rows = con.execute(
        "select campaign_id, campaign_name, sum(spend_aed) from marts.fct_ad_spend_daily where platform = 'google_ads' "
        "and campaign_id = ? group by 1, 2", [GOOGLE_BRAND_CAMPAIGN_ID]).fetchall()
    if not brand_rows:
        raise SystemExit(f"no spend found for the Google brand campaign {GOOGLE_BRAND_CAMPAIGN_ID}")
    brand = ({x for i, n, _ in brand_rows for x in (i, n)}, sum(float(s) for _, _, s in brand_rows))
    checks = {
        "data_start": con.execute("select min(session_start_at) from intermediate.int_sessions").fetchall()[0][0],
        "duplicate session keys": con.execute(
            "select count(*) - count(distinct session_key) from intermediate.int_sessions").fetchall()[0][0],
        "sessions with a null channel, client or start": con.execute(
            "select count(*) from intermediate.int_sessions where session_channel is null or user_pseudo_id is null "
            "or session_start_at is null").fetchall()[0][0],
        "web orders missing from fct_orders or without net revenue": missing,
    }
    return list(orders.values()), lost, spend, meta, brand, checks


def drop_direct(path: list[tuple]) -> list[tuple]:
    """Remove direct touches when anything else is on the path; a direct-only path stays direct."""
    return [t for t in path if t[0] != "direct"] or path


# ---------------------------------------------------------------- comparison
def compare(orders: list[dict], lost: list[list[tuple]], direct: str) -> dict[str, dict[str, dict[str, float]]]:
    """{model: {"orders": {channel: n}, "revenue": {channel: aed}}}. direct is 'kept' or 'dropped'."""
    prep = drop_direct if direct == "dropped" else (lambda p: p)
    out = {}
    for model in MODELS:
        n, rev = defaultdict(float), defaultdict(float)
        if model == "markov":
            usable = [o for o in orders if o["warehouse"] != "unattributed"]
            shares, _ = markov_shares([[c for c, _ in prep(o["path"])] for o in usable],
                                      [[c for c, _ in prep(p)] for p in lost])
            net = sum(o["net"] for o in usable)
            for c, s in shares.items():
                n[c], rev[c] = s * len(usable), s * net
            for o in orders:
                if o["warehouse"] == "unattributed":
                    n["unattributed"] += 1
                    rev["unattributed"] += o["net"]
        else:
            for o in orders:
                path = o["path"] if model == "last non-direct" else prep(o["path"])
                for c, w in rule_credit(model, path).items():
                    n[c] += w
                    rev[c] += w * o["net"]
        assert abs(sum(n.values()) - len(orders)) < 1e-6, model
        out[model] = {"orders": dict(n), "revenue": dict(rev)}
    return out


def meta_campaigns(orders: list[dict], meta: dict, direct: str) -> list[list[str]]:
    """Orders and verified ROAS per Meta web campaign. Meta UTMs carry the campaign id. Markov and Shapley
    are left out: with campaigns as players they are different, sparser models."""
    prep = drop_direct if direct == "dropped" else (lambda p: p)
    rules = [m for m in MODELS if m not in ("markov", "shapley")]
    groups = {"prospecting": [], "retargeting": []}
    n, rev = defaultdict(float), defaultdict(float)
    for o in orders:
        path = [(camp if c == "meta_ads" else c, age) for (c, age), camp in zip(o["path"], o["campaigns"])]
        for m in rules:
            for c, w in rule_credit(m, path if m == "last non-direct" else prep(path)).items():
                n[m, c] += w
                rev[m, c] += w * o["net"]
    rows = []
    for i, (name, spend) in meta.items():
        groups["retargeting" if name.startswith("RT_") else "prospecting"].append(i)
        rows.append([name] + [f"{n[m, i]:,.1f} / {rev[m, i] / spend:.2f}" for m in rules])
    for g, ids in groups.items():
        spend = sum(meta[i][1] for i in ids)
        rows.append([f"all {g} (AED {spend:,.0f})"]
                    + [f"{sum(n[m, i] for i in ids):,.1f} / {sum(rev[m, i] for i in ids) / spend:.2f}" for m in rules])
    return table(["orders / ROAS"] + rules, rows)


def google_brand_split(orders: list[dict], spend: dict[str, float], brand: tuple[set[str], float]) -> dict:
    """{model: {"brand" | "nonbrand" | "meta_ads": verified ROAS}}, direct kept as a touch. Google UTMs carry the
    campaign name, so a touch is brand when its campaign is any name or id of a brand campaign."""
    labels, brand_spend = brand
    out = {}
    for m in (m for m in MODELS if m not in ("markov", "shapley")):
        rev = defaultdict(float)
        for o in orders:
            path = [(("brand" if camp in labels else "nonbrand") if c == "google_ads" else c, age)
                    for (c, age), camp in zip(o["path"], o["campaigns"])]
            for c, w in rule_credit(m, path).items():
                rev[c] += w * o["net"]
        out[m] = {"brand": rev["brand"] / brand_spend,
                  "nonbrand": rev["nonbrand"] / (spend["google_ads"] - brand_spend),
                  "meta_ads": rev["meta_ads"] / spend["meta_ads"]}
    return out


def since_last_order(orders: list[dict]) -> list[dict]:
    """Sensitivity: start each path after the client's previous web order. If no session is left, the order
    keeps the warehouse's channel, as an order with no session does in the base case."""
    previous, out = {}, []
    for o in sorted(orders, key=lambda x: x["ordered_at"]):
        prev = previous.get(o["client"]) if o["client"] else None
        keep = [t for t, s in zip(o["path"], o["starts"]) if prev is None or s > prev] if o["starts"] else o["path"]
        out.append({**o, "path": keep or [(o["warehouse"], 0.0)]})
        if o["client"]:
            previous[o["client"]] = o["ordered_at"]
    return out


def within_window(orders: list[dict], lost: list[list[tuple]], days: int) -> tuple[list[dict], list[list[tuple]]]:
    """Sensitivity: the same paths with only the touches from the last `days` days. The visit that placed the order
    starts minutes before it, so no path empties. Must not exceed WINDOW_DAYS, which is all the SQL returns."""
    assert days <= WINDOW_DAYS
    out = []
    for o in orders:
        keep = [i for i, (_, age) in enumerate(o["path"]) if age < days]
        out.append({**o, "path": [o["path"][i] for i in keep], "campaigns": [o["campaigns"][i] for i in keep],
                    "starts": [o["starts"][i] for i in keep] if o["starts"] else []})
    return out, [[t for t in p if t[1] < days] for p in lost]


def first_orders(orders: list[dict]) -> list[dict]:
    """Sensitivity: each client's first web order only, so no touch comes from someone who already bought here.
    GA4 records no logins, so an earlier order is the only sign of an existing customer, and orders from before the
    data starts can't be seen. Orders without a client id can't be linked, so they stay."""
    seen, out = set(), []
    for o in sorted(orders, key=lambda x: x["ordered_at"]):
        if o["client"] is None or o["client"] not in seen:
            out.append(o)
        seen.add(o["client"])
    return out


def meta_groups(orders: list[dict], meta: dict) -> dict[str, dict[str, dict[str, float]]]:
    """{rule: {"prospecting" | "retargeting": {"orders": n, "roas": x}}}, direct kept as a touch."""
    group = {i: "retargeting" if name.startswith("RT_") else "prospecting" for i, (name, _) in meta.items()}
    spend = defaultdict(float)
    for i, (_, s) in meta.items():
        spend[group[i]] += s
    out = {}
    for m in (m for m in MODELS if m not in ("markov", "shapley")):
        n, rev = defaultdict(float), defaultdict(float)
        for o in orders:
            path = [(group[camp] if c == "meta_ads" else c, age) for (c, age), camp in zip(o["path"], o["campaigns"])]
            for c, w in rule_credit(m, path).items():
                n[c] += w
                rev[c] += w * o["net"]
        out[m] = {g: {"orders": n[g], "roas": rev[g] / spend[g]} for g in spend}
    return out


# ---------------------------------------------------------------- output
def case_tables(cases: list[tuple], spend: dict[str, float], meta: dict) -> list[str]:
    """Two tables over cases of (label, orders, lost): Google and Meta by model, then Meta by campaign type."""
    by_channel, by_group = [], []
    for label, orders, lost in cases:
        res = compare(orders, lost, "kept")
        for c in PAID:
            by_channel.append([label, c] + [f"{res[m]['orders'][c]:,.0f} / {res[m]['revenue'][c] / spend[c]:.2f}" for m in MODELS])
        groups = meta_groups(orders, meta)
        for g in ("prospecting", "retargeting"):
            by_group.append([label, g] + [f"{v[g]['orders']:,.0f} / {v[g]['roas']:.2f}" for v in groups.values()])
    rules = [m for m in MODELS if m not in ("markov", "shapley")]
    return table(["orders / ROAS", "channel"] + MODELS, by_channel) + table(["orders / ROAS", "Meta campaigns"] + rules, by_group)


def table(header: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)] \
        + ["| " + " | ".join(r) + " |" for r in rows] + [""]


def credit_table(res: dict, total: int) -> list[str]:
    rows = []
    for c in CHANNELS + ["unattributed"]:
        vals = [res[m]["orders"].get(c, 0.0) for m in MODELS]
        spread = max(vals) - min(vals)
        rows.append([c] + [f"{v:,.1f} ({v / total:.1%})" for v in vals] + [f"{spread:,.1f} ({spread / total * 100:.1f} pts)"])
    return table(["channel"] + MODELS + ["spread"], rows)


def roas_table(res: dict, spend: dict[str, float]) -> list[str]:
    rows = []
    for c in PAID:
        vals = [res[m]["revenue"].get(c, 0.0) / spend[c] for m in MODELS]
        rows.append([c] + [f"{v:.2f}" for v in vals] + [f"{max(vals) - min(vals):.2f}"])
    meta = [res[m]["revenue"]["meta_ads"] / sum(res[m]["revenue"][c] for c in PAID) for m in MODELS]
    rows.append(["Meta share of paid credited revenue"] + [f"{v:.1%}" for v in meta]
                + [f"{(max(meta) - min(meta)) * 100:.1f} pts"])
    return table(["verified ROAS"] + MODELS + ["spread"], rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--markdown", help="also write the results to this Markdown file")
    args = ap.parse_args()
    markdown = Path(args.markdown).resolve() if args.markdown else None

    orders, lost, spend, meta, brand, checks = load()
    total = len(orders)
    kept, dropped = compare(orders, lost, "kept"), compare(orders, lost, "dropped")

    # the warehouse rule must come back exactly, channel by channel
    warehouse = Counter(o["warehouse"] for o in orders)
    rebuilt = {c: round(v) for c, v in kept["last non-direct"]["orders"].items() if v}
    if rebuilt != dict(warehouse):
        raise SystemExit(f"last non-direct does not reproduce the warehouse: {rebuilt} vs {dict(warehouse)}")
    # and the per-order Shapley shortcut must equal the full calculation over every coalition
    exact = shapley_exact(Counter(frozenset(c for c, _ in o["path"]) for o in orders))
    assert all(abs(exact[c] - kept["shapley"]["orders"][c]) < 1e-6 for c in exact)

    lengths = Counter(0 if o["fallback"] else len(o["path"]) for o in orders)
    sets = [{c for c, _ in o["path"]} for o in orders]
    order_sets = Counter(frozenset(s) for s in sets if "unattributed" not in s)
    all_sets = order_sets + Counter(frozenset(c for c, _ in p) for p in lost)
    restarted = since_last_order(orders)
    crosses = sum(len(o["path"]) for o in orders) - sum(len(o["path"]) for o in restarted)
    mature = [o for o in orders if (o["ordered_at"] - checks["data_start"]).total_seconds() >= WINDOW_DAYS * 86400]
    only = markov_shares([[c for c, _ in o["path"]] for o in orders if o["warehouse"] != "unattributed"], [])[0]

    out = ["# Attribution model comparison", "",
           "Output of `python analyses/attribution_comparison/compare_models.py`.",
           "The data is SYNTHETIC, so every number is a property of the simulation, not a business finding. The generator",
           "labels true channels with last non-direct touch, so nothing here shows which model is most accurate.", "",
           f"{total:,} verified web orders, 30-day lookback, GA4 sessions as touches. Time decay half-life: "
           f"{HALF_LIFE_DAYS:g} days.", "",
           "## Credit by channel and model, direct kept as a touch", ""]
    out += credit_table(kept, total)
    out += ["## Verified ROAS, direct kept as a touch", "",
            "Net revenue split by the same credit, over web campaign spend. Markov works on totals, so its revenue "
            "assumes the average order value for every channel.", ""]
    out += roas_table(kept, spend)
    out += ["## Same tables with direct dropped whenever another channel is on the path", ""]
    out += credit_table(dropped, total) + roas_table(dropped, spend)
    out += ["## Inside Meta: orders and verified ROAS by web campaign", "", "Direct kept as a touch:", ""]
    out += meta_campaigns(orders, meta, "kept") + ["Direct dropped:", ""] + meta_campaigns(orders, meta, "dropped")
    out += [f"Direct kept, only the {len(mature):,} orders with a full 30-day window (orders are comparable across "
            "models; ROAS is not, because spend covers the whole period):", ""] + meta_campaigns(mature, meta, "kept")
    split = google_brand_split(orders, spend, brand)
    out += ["## Google with and without brand search: verified ROAS", "",
            "Direct kept as a touch. Brand search is the one brand campaign, under both of its names.", ""]
    out += table(["verified ROAS"] + list(split), [[label] + [f"{v[k]:.2f}" for v in split.values()] for label, k in (
        ("Google brand search", "brand"), ("Google without brand search", "nonbrand"), ("Meta", "meta_ads"))])
    out += ["## Path length", "", "Sessions in the 30 days before the order. 0 means no session: the order keeps the "
            "channel the checkout fallback gave it.", ""]
    out += table(["sessions", "orders", "share"], [[str(k), f"{v:,}", f"{v / total:.1%}"] for k, v in sorted(lengths.items())])
    facts = [
        ("orders with 2 or more sessions", sum(v for k, v in lengths.items() if k > 1)),
        ("orders with more than one distinct channel", sum(len(s) > 1 for s in sets)),
        ("orders with no Google or Meta touch (3 of them unattributed)", sum(not (s & set(PAID)) for s in sets)),
        ("orders with both a Google and a Meta touch", sum(set(PAID) <= s for s in sets)),
        ("orders with a direct touch", sum("direct" in s for s in sets)),
        ("orders with direct touches only", sum(s == {"direct"} for s in sets)),
        ("orders whose window starts before the data does", total - len(mature)),
        ("touches that predate the same client's previous order", crosses),
        ("non-converting visitor paths used by Markov", len(lost)),
        ("channel sets seen, of 127 possible", len(all_sets)),
        ("channel sets with 30 or more orders", sum(v >= 30 for v in order_sets.values())),
    ] + [(k, v) for k, v in checks.items() if k != "data_start"]
    out += ["## Checks and oddities", ""] + table(["check", "value"], [[k, f"{v:,}"] for k, v in facts])

    out += ["## Sensitivity: Google and Meta orders", "", "Direct kept as a touch unless stated.", ""]
    reset = compare(restarted, lost, "kept")
    late = compare(mature, lost, "kept")
    rows = []
    for label, res, n in (("base", kept, total), ("direct dropped", dropped, total),
                          ("path restarts after a previous order", reset, total),
                          (f"only the {len(mature):,} orders with a full 30-day window", late, len(mature))):
        for c in PAID:
            rows.append([label, c] + [f"{res[m]['orders'][c]:,.0f} ({res[m]['orders'][c] / n:.1%})" for m in MODELS])
    out += table(["case", "channel"] + MODELS, rows)
    out += ["Markov without the non-converting paths gives Google "
            f"{only['google_ads']:.1%} and Meta {only['meta_ads']:.1%} of attributed orders.", ""]

    out += ["## Sensitivity: lookback window", "",
            "The same orders with only the touches from the last 7, 14 or 30 days. Direct kept as a touch. Last touch can't "
            "change, because the last visit is always inside the window.", ""]
    out += case_tables([(f"{d} days", *within_window(orders, lost, d)) for d in LOOKBACKS], spend, meta)
    new = first_orders(orders)
    out += ["## Sensitivity: first orders only", "",
            f"GA4 records no logins here, so returning customers can only be spotted by an earlier web order. Keeping each "
            f"client's first order leaves {len(new):,} of {total:,} orders. Spend still includes ads shown to existing "
            "customers, so ROAS is slightly low.", ""]
    out += case_tables([("all orders", orders, lost), ("first orders only", new, lost)], spend, meta)

    text = "\n".join(out)
    print(text)
    if markdown:
        markdown.write_text(text)


if __name__ == "__main__":
    main()
