"""Seeded generator for the Wadi & Weft (FICTIONAL) marketing dataset.

Everything this script writes is SYNTHETIC. It mimics the shape of real exports
(storefront, Stripe, Google Ads, Meta Ads, Apple Search Ads, AppsFlyer, GA4)
so that dbt models built on it would work on the real sources, but no row
describes a real person, order, campaign or company.

Usage:
    python generator/generate.py --config generator/config.yaml --out data

The same seed and config always produce the same files.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import random
import string
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import yaml

UTC = timezone.utc
SITE = "https://www.wadiandweft.example"
COUNTRY_NAMES = {"AE": "United Arab Emirates", "SA": "Saudi Arabia"}
# Relative traffic by local hour (Asia/Dubai); evenings are busiest.
HOUR_WEIGHTS = np.array([2, 1.2, 0.8, 0.5, 0.4, 0.5, 0.9, 1.5, 2.2, 2.8, 3.2, 3.4,
                         3.5, 3.4, 3.3, 3.4, 3.6, 4.0, 4.6, 5.2, 5.8, 6.0, 5.2, 3.6])
HOUR_WEIGHTS = HOUR_WEIGHTS / HOUR_WEIGHTS.sum()


# --------------------------------------------------------------------------- helpers
class Ids:
    """Deterministic id factory."""

    def __init__(self, rnd: random.Random):
        self.rnd = rnd
        self.counters = defaultdict(int)

    def token(self, n: int, alphabet: str = string.ascii_letters + string.digits) -> str:
        return "".join(self.rnd.choice(alphabet) for _ in range(n))

    def stripe(self, prefix: str) -> str:
        return f"{prefix}_{self.token(24)}"

    def seq(self, name: str, start: int) -> int:
        self.counters[name] += 1
        return start + self.counters[name]

    def gclid(self) -> str:
        return "Cj0KCQiA" + self.token(80, string.ascii_letters + string.digits + "_-")

    def fbclid(self) -> str:
        return "IwAR" + self.token(58, string.ascii_letters + string.digits + "_-")

    def appsflyer_id(self) -> str:
        return f"{self.rnd.randint(10**12, 10**13 - 1)}-{self.rnd.randint(10**18, 10**19 - 1)}"


def iso(ts: datetime) -> str:
    return ts.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")[:-4] + "Z"


def write_csv(path: Path, rows: list[dict], fieldnames: list[str], title_rows: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        for line in title_rows or []:
            f.write(line + "\n")
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def money(x: float) -> float:
    return float(f"{x:.2f}")


# --------------------------------------------------------------------------- model objects
@dataclass
class Ad:
    platform: str
    campaign_id: str
    ad_group_id: str
    ad_group_name: str
    ad_id: str
    ad_name: str
    weight: float


@dataclass
class Visitor:
    visitor_id: str              # GA4 user_pseudo_id / ga_client_id
    market: str
    city: str
    first_seen: datetime
    device: str
    first_source: tuple          # (source, medium, campaign name)
    session_number: int = 0
    customer_id: int | None = None
    cookie: dict | None = None   # last touch with UTMs or click ids (what the storefront stores)
    truth_touch: dict | None = None  # last non-direct touch of any kind (ground truth)
    google_clicks: list = field(default_factory=list)  # (ts, Ad)
    meta_clicks: list = field(default_factory=list)


# --------------------------------------------------------------------------- generator
class Generator:
    def __init__(self, cfg: dict, out: Path):
        self.cfg = cfg
        self.out = out
        self.np = np.random.default_rng(cfg["seed"])
        self.rnd = random.Random(cfg["seed"])
        self.ids = Ids(self.rnd)
        self.tz = ZoneInfo(cfg["company"]["business_timezone"])
        self.weekend_days = self._weekend_days()
        self.start = date.fromisoformat(cfg["window"]["start_date"])
        self.days = [self.start + timedelta(days=i) for i in range(cfg["window"]["days"])]
        self.cutoff = datetime.combine(self.days[-1] + timedelta(days=1), datetime.min.time(), self.tz)

        # outputs
        self.customers: dict[int, dict] = {}
        self.orders: list[dict] = []
        self.order_lines: list[dict] = []
        self.stripe_customers: dict[int, dict] = {}
        self.payment_intents: list[dict] = []
        self.charges: list[dict] = []
        self.refunds: list[dict] = []
        self.disputes: list[dict] = []
        self.ga4_events: dict[str, list] = defaultdict(list)
        self.ad_daily: list[dict] = []          # true delivery by ad x account-local date
        self.click_view: list[dict] = []
        self.claims: list[dict] = []            # platform-claimed conversions
        self.installs: list[dict] = []
        self.inapp_events: list[dict] = []
        self.truth_orders: list[dict] = []
        self.fx: dict[date, dict] = {}
        self._daily_rows: dict = {}

        self.visitors: dict[str, Visitor] = {}
        self.visitors_by_day: dict[date, list[str]] = defaultdict(list)
        self.app_users: list[dict] = []

        self._build_fx()
        self._build_catalog()
        self._build_campaigns()

    # ------------------------------------------------------------------ setup
    def _weekend_days(self) -> set[int]:
        names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        return {names.index(x) for x in self.cfg["calendar"]["weekend_days"]}

    def _build_fx(self):
        f = self.cfg["fx"]
        for d in self.days + [self.days[-1] + timedelta(days=i) for i in range(1, 40)]:
            n = lambda: 1 + self.np.normal(0, f["daily_noise_bps"] / 10_000)
            self.fx[d] = {"AED": f["aed_per_usd"] * n(), "SAR": f["sar_per_usd"] * n(), "USD": 1.0}

    def to_usd(self, amount: float, ccy: str, d: date) -> float:
        return amount / self.fx[d][ccy]

    def convert(self, amount: float, src: str, dst: str, d: date) -> float:
        return self.to_usd(amount, src, d) * self.fx[d][dst]

    def _build_catalog(self):
        c = self.cfg["catalog"]
        self.products = []
        cats = list(c["categories"].items())
        names = {"apparel": ["Linen Kaftan", "Cotton Abaya", "Desert Shirt", "Weave Scarf", "Loom Trousers",
                             "Dune Dress", "Palm Tunic", "Oasis Kimono", "Sand Overshirt", "Breeze Shorts"],
                 "home": ["Sadu Cushion", "Weft Throw", "Palm Placemat Set", "Clay Vase", "Loom Rug",
                          "Date Bowl", "Oud Candle", "Majlis Pouf", "Linen Napkins", "Rattan Basket"]}
        for i in range(c["n_products"]):
            cat = cats[0][0] if i < c["n_products"] * cats[0][1]["share"] else cats[1][0]
            lo, hi = c["categories"][cat]["price_aed"]
            base = self.rnd.choice(names[cat])
            self.products.append({
                "product_id": 8_000_000 + i + 1,
                "sku": f"WW-{cat[:2].upper()}-{i + 1:03d}",
                "title": f"{base} {self.rnd.choice(['Sand', 'Indigo', 'Olive', 'Ivory', 'Rust'])}",
                "category": cat,
                "price_aed": round(self.np.uniform(lo, hi) / 5) * 5,
            })
        pop = self.np.dirichlet(np.ones(len(self.products)) * 0.8)
        self.product_weights = pop

    def _build_campaigns(self):
        s = self.cfg["ad_structure"]
        self.campaigns = []
        for c in self.cfg["campaigns"]:
            c = dict(c)
            ads = []
            for g in range(s["ad_groups_per_campaign"]):
                gid = f"{c['campaign_id']}{g + 1:02d}"
                gname = f"{c['name'].split('_')[0]}_{['Core', 'Lookalike', 'Prospecting', 'Broad'][g % 4]}_{g + 1}"
                for a in range(s["ads_per_ad_group"]):
                    ads.append(Ad(c["platform"], c["campaign_id"], gid, gname,
                                  f"{gid}{a + 1:03d}", f"{gname}_creative_{a + 1}",
                                  float(self.np.uniform(0.5, 1.5))))
            tot = sum(a.weight for a in ads)
            for a in ads:
                a.weight /= tot
            c["ads"] = ads
            self.campaigns.append(c)
        self.by_id = {c["campaign_id"]: c for c in self.campaigns}

    def campaign_name(self, c: dict, day_idx: int) -> str:
        r = c.get("rename")
        return r["new_name"] if r and day_idx >= r["on_day"] else c["name"]

    def active(self, c: dict, day_idx: int) -> bool:
        return not ("paused_from_day" in c and day_idx >= c["paused_from_day"])

    def account(self, platform: str) -> dict:
        return self.cfg["ad_accounts"][platform]

    # ------------------------------------------------------------------ time
    def rand_ts(self, d: date) -> datetime:
        h = int(self.np.choice(24, p=HOUR_WEIGHTS))
        sec = int(self.np.integers(0, 3600))
        return datetime(d.year, d.month, d.day, h, 0, tzinfo=self.tz) + timedelta(seconds=sec)

    def local_date(self, ts: datetime, platform: str) -> date:
        return ts.astimezone(ZoneInfo(self.account(platform)["timezone"])).date()

    # ------------------------------------------------------------------ visitors
    def new_visitor(self, ts: datetime, market: str | None, first_source: tuple) -> Visitor:
        mk = self.cfg["markets"]
        if market in (None, "ALL"):
            market = "AE" if self.rnd.random() < mk["AE"]["share_of_new_visitors"] else "SA"
        cid = f"{self.rnd.randint(10**8, 10**10)}.{int(ts.timestamp())}"
        v = Visitor(cid, market, self.rnd.choice(mk[market]["cities"]), ts,
                    self.rnd.choices(["mobile", "desktop", "tablet"], [0.74, 0.22, 0.04])[0], first_source)
        self.visitors[cid] = v
        return v

    def returning_visitor(self, d: date, market: str | None, require_cart: bool = False) -> Visitor | None:
        look = self.cfg["visitors"]["returning_lookback_days"]
        for _ in range(8):
            back = min(int(self.np.geometric(0.15)), look)
            pool = self.visitors_by_day.get(d - timedelta(days=back))
            if not pool:
                continue
            v = self.visitors[self.rnd.choice(pool)]
            if market in (None, "ALL") or v.market == market:
                return v
        return None

    # ------------------------------------------------------------------ delivery + sessions
    def simulate(self):
        s = self.cfg["ad_structure"]
        for di, d in enumerate(self.days):
            weekend = d.weekday() in self.weekend_days
            sessions = []
            for c in self.campaigns:
                if not self.active(c, di):
                    continue
                spend_total = c["daily_budget"] * (s["weekend_multiplier"] if weekend else 1.0) \
                    * float(self.np.lognormal(0, s["budget_daily_noise"]))
                spend_total = min(spend_total, c["daily_budget"] * 1.6)
                cpc = c["cpc"] * float(self.np.lognormal(0, 0.08))
                n_clicks = max(0, int(round(spend_total / cpc)))
                split = self.np.multinomial(n_clicks, [a.weight for a in c["ads"]])
                for ad, k in zip(c["ads"], split):
                    for _ in range(int(k)):
                        ts = self.rand_ts(d)
                        click = {"ts": ts, "ad": ad, "campaign": c, "cost": cpc, "day_idx": di}
                        self._register_click(click)
                        if c["objective"] == "web":
                            if self.rnd.random() < s["click_to_session_rate"]:
                                sessions.append(("paid", ts, click))
                        else:
                            if self.rnd.random() < c["install_rate"]:
                                self._install(ts + timedelta(minutes=int(self.np.integers(1, 90))), c, ad, ts)
            for chan, p in self.cfg["unpaid_web"].items():
                for _ in range(int(self.np.poisson(p["sessions"] * (1.1 if weekend else 1.0)))):
                    sessions.append((chan, self.rand_ts(d), None))
            sessions.sort(key=lambda x: x[1])
            for kind, ts, click in sessions:
                self._session(di, d, kind, ts, click)
            self._organic_installs(d)
        self._app_purchases()
        self._payments_aftermath()

    def _register_click(self, click: dict):
        c, ad, ts = click["campaign"], click["ad"], click["ts"]
        acct_day = self.local_date(ts, c["platform"])
        key = (c["platform"], acct_day, ad.ad_id)
        click["acct_day"] = acct_day
        self._daily(key, c, ad, click["day_idx"])["clicks"] += 1
        self._daily(key, c, ad, click["day_idx"])["cost"] += click["cost"]
        if c["platform"] == "google_ads":
            click["gclid"] = self.ids.gclid() if self.rnd.random() < self.cfg["checkout_capture"]["google_click_has_gclid_rate"] else None
            if click["gclid"] and c["objective"] == "web":
                self.click_view.append({
                    "gclid": click["gclid"], "click_date": acct_day.isoformat(),
                    "click_timestamp_account_tz": ts.astimezone(ZoneInfo(self.account("google_ads")["timezone"])).isoformat(),
                    "campaign_id": c["campaign_id"], "ad_group_id": ad.ad_group_id, "ad_id": ad.ad_id,
                    "device": self.rnd.choices(["MOBILE", "DESKTOP", "TABLET"], [0.74, 0.22, 0.04])[0],
                })
        elif c["platform"] == "meta_ads":
            click["fbclid"] = self.ids.fbclid()



    def _daily(self, key, c, ad, di):
        row = self._daily_rows.get(key)
        if row is None:
            row = {"platform": key[0], "date": key[1], "campaign_id": c["campaign_id"],
                   "campaign_name": self.campaign_name(c, di), "campaign_type": c["type"],
                   "ad_group_id": ad.ad_group_id, "ad_group_name": ad.ad_group_name,
                   "ad_id": ad.ad_id, "ad_name": ad.ad_name, "clicks": 0, "cost": 0.0,
                   "ctr": c["ctr"], "installs_true": 0}
            self._daily_rows[key] = row
        return row

    # utm tagging of a paid click, as the ad platforms would build the landing URL
    def _utms(self, c: dict, ad: Ad, di: int) -> dict:
        if c["platform"] == "google_ads":
            # manual tagging by campaign NAME: breaks when the campaign is renamed
            return {"utm_source": "google", "utm_medium": "cpc", "utm_campaign": self.campaign_name(c, di),
                    "utm_content": ad.ad_id}
        return {"utm_source": self.rnd.choice(["facebook", "instagram"]), "utm_medium": "paid_social",
                "utm_campaign": c["campaign_id"], "utm_content": ad.ad_id}

    def _session(self, di: int, d: date, kind: str, ts: datetime, click: dict | None):
        vcfg = self.cfg["visitors"]
        utm, gclid, fbclid, campaign, source = {}, None, None, None, None
        if kind == "paid":
            c, ad = click["campaign"], click["ad"]
            campaign = c
            gclid, fbclid = click.get("gclid"), click.get("fbclid")
            utm = self._utms(c, ad, di)
            ret_share = vcfg["retargeting_returning_share"] if c.get("retargeting") else vcfg["paid_returning_share"]
            v = self.returning_visitor(d, c["market"]) if self.rnd.random() < ret_share else None
            if v is None:
                v = self.new_visitor(ts, c["market"], (utm["utm_source"], utm["utm_medium"], utm["utm_campaign"]))
            channel = c["platform"]
            cvr = c["cvr"]
            if c["platform"] == "google_ads":
                v.google_clicks.append((ts, ad, click["acct_day"]))
            else:
                v.meta_clicks.append((ts, ad, click["acct_day"]))
        else:
            p = self.cfg["unpaid_web"][kind]
            ret = p.get("returning_share", 0.15)
            v = self.returning_visitor(d, None) if self.rnd.random() < ret else None
            if kind == "email":
                utm = {"utm_source": "newsletter", "utm_medium": "email",
                       "utm_campaign": f"weekly_edit_{d.isocalendar()[1]:02d}", "utm_content": "hero"}
            first = {"organic_search": ("google", "organic", "(organic)"), "direct": ("(direct)", "(none)", "(direct)"),
                     "email": ("newsletter", "email", utm.get("utm_campaign", "")),
                     "referral": ("blog.example.org", "referral", "(referral)"),
                     "organic_social": ("l.instagram.com", "referral", "(referral)")}[kind]
            if v is None:
                if kind == "email":
                    return  # emails only reach people we already know
                v = self.new_visitor(ts, None, first)
            channel = kind
            cvr = p["cvr"]
            source = first

        v.session_number += 1
        self.visitors_by_day[d].append(v.visitor_id)
        touch = {"channel": channel, "campaign_id": campaign["campaign_id"] if campaign else None,
                 "ts": ts, **utm, "gclid": gclid, "fbclid": fbclid}
        if channel != "direct":
            v.truth_touch = touch
        if utm or gclid or fbclid:
            v.cookie = touch

        if v.customer_id:
            cvr *= vcfg["existing_customer_cvr_multiplier"]
        converts = self.rnd.random() < cvr
        self._ga4_session(v, ts, utm, gclid, fbclid, source, converts, self._referrer(kind, utm))
        if converts:
            order_ts = ts + timedelta(minutes=int(self.np.integers(3, 35)))
            if order_ts < self.cutoff:
                self._web_order(v, order_ts)

    # ------------------------------------------------------------------ GA4
    @staticmethod
    def _referrer(kind: str, utm: dict) -> str | None:
        """page_referrer GA4 records on a session's landing page. Direct visits and email
        (mail apps strip it) send none. No randomness, so the rest of the dataset is unchanged."""
        if kind == "paid":
            if utm.get("utm_source") == "google":
                return "https://www.google.com/"
            return "https://l.instagram.com/" if utm.get("utm_source") == "instagram" else "https://l.facebook.com/"
        return {"organic_search": "https://www.google.com/",
                "referral": "https://blog.example.org/",
                "organic_social": "https://l.instagram.com/"}.get(kind)

    def _ga4_session(self, v, ts, utm, gclid, fbclid, source, converts, referrer=None):
        sid = int(ts.timestamp())
        q = dict(utm)
        if gclid:
            q["gclid"] = gclid
        if fbclid:
            q["fbclid"] = fbclid
        landing = f"{SITE}/{self.rnd.choice(['', 'collections/apparel', 'collections/home', 'products/linen-kaftan'])}"
        if q:
            landing += "?" + "&".join(f"{k}={val}" for k, val in q.items())
        cts = {}
        if utm:
            cts = {"manual_source": utm["utm_source"], "manual_medium": utm["utm_medium"],
                   "manual_campaign_name": utm["utm_campaign"], "manual_content": utm.get("utm_content")}
        if gclid:
            cts["gclid"] = gclid
        if source and not utm:
            cts.setdefault("manual_source", None)
        self._session_ctx = {"v": v, "sid": sid, "landing": landing, "cts": cts or None, "t": ts, "referrer": referrer}
        names = []
        if v.session_number == 1:
            names.append("first_visit")
        names += ["session_start", "page_view"]
        if converts or self.rnd.random() < 0.55:
            names.append("view_item")
        if converts or self.rnd.random() < 0.12:
            names.append("add_to_cart")
        if converts or self.rnd.random() < 0.04:
            names.append("begin_checkout")
        t = ts
        for i, n in enumerate(names):
            t = t + timedelta(seconds=int(self.np.integers(1, 90)) if i else 0)
            self._ga4_event(n, t, first_event=(i == 0))

    def _ga4_event(self, name, ts, first_event=False, ecommerce=None, extra_params=None):
        ctx = self._session_ctx
        v = ctx["v"]
        params = [
            {"key": "ga_session_id", "value": {"int_value": ctx["sid"]}},
            {"key": "ga_session_number", "value": {"int_value": v.session_number}},
            {"key": "page_location", "value": {"string_value": ctx["landing"] if first_event or name == "session_start"
                                               else f"{SITE}/{'checkout' if 'checkout' in name or name == 'purchase' else 'products/item'}"}},
            {"key": "engaged_session_event", "value": {"int_value": 1}},
        ]
        if ctx.get("referrer") and name in ("first_visit", "session_start", "page_view"):
            params.append({"key": "page_referrer", "value": {"string_value": ctx["referrer"]}})
        for k, val in (extra_params or {}).items():
            params.append({"key": k, "value": {"string_value": val} if isinstance(val, str) else {"double_value": val}})
        local = ts.astimezone(self.tz)
        fs = v.first_source
        ev = {
            "event_date": local.strftime("%Y%m%d"),
            "event_timestamp": int(ts.timestamp() * 1_000_000),
            "event_name": name,
            "event_params": params,
            "user_pseudo_id": v.visitor_id,
            "user_id": None,
            "user_first_touch_timestamp": int(v.first_seen.timestamp() * 1_000_000),
            "platform": "WEB",
            "stream_id": "7421150093",
            "device": {"category": v.device, "operating_system": "iOS" if v.device == "mobile" and self.rnd.random() < 0.55 else ("Android" if v.device == "mobile" else "Windows")},
            "geo": {"country": COUNTRY_NAMES[v.market], "city": v.city},
            "traffic_source": {"source": fs[0], "medium": fs[1], "name": fs[2]},
            "collected_traffic_source": ctx["cts"] if name in ("session_start", "page_view", "first_visit") else None,
            "ecommerce": ecommerce,
        }
        self.ga4_events[ev["event_date"]].append(ev)

    # ------------------------------------------------------------------ orders
    def _customer(self, ts: datetime, market: str, city: str, platform: str, acq: dict) -> int:
        cid = self.ids.seq("customer", 7_100_000)
        email = f"customer_{cid}@example.invalid"
        self.customers[cid] = {
            "customer_id": cid,
            "created_at": iso(ts),
            "email_sha256": hashlib.sha256(email.encode()).hexdigest(),
            "country_code": market,
            "city": city,
            "signup_platform": platform,
            "accepts_marketing": self.rnd.random() < 0.58,
        }
        self.stripe_customers[cid] = {"id": self.ids.stripe("cus"), "created": int(ts.timestamp()),
                                      "email": email, "metadata": json.dumps({"shop_customer_id": str(cid)}),
                                      "address_country": market}
        return cid

    def _basket(self, d: date):
        c = self.cfg["catalog"]
        n = 1 + int(self.np.poisson(c["items_per_order_mean"] - 1))
        lines, subtotal = [], 0.0
        for _ in range(n):
            p = self.products[int(self.np.choice(len(self.products), p=self.product_weights))]
            qty = 1 if self.rnd.random() < 0.85 else 2
            lines.append((p, qty))
            subtotal += p["price_aed"] * qty
        discount = subtotal * c["discount_rate"] if self.rnd.random() < c["discount_order_share"] else 0.0
        shipping = 0.0 if subtotal - discount >= c["free_shipping_over_aed"] else c["shipping_fee_aed"]
        return lines, subtotal, discount, shipping

    def _create_order(self, ts: datetime, customer_id: int, market: str, platform: str,
                      metadata: dict, truth: dict) -> dict:
        d = ts.astimezone(self.tz).date()
        lines, subtotal, discount, shipping = self._basket(d)
        vat = (subtotal - discount + shipping) * self.cfg["markets"][market]["vat_rate"]
        total_aed = subtotal - discount + shipping + vat
        ccy = self.cfg["markets"][market]["charge_currency"]
        total_ccy = total_aed if ccy == "AED" else self.convert(total_aed, "AED", ccy, d)
        n = self.ids.seq("order", 100_000)
        order_id = f"WW-{n}"
        order = {
            "order_id": order_id, "order_number": n, "customer_id": customer_id,
            "created_at": iso(ts), "source_platform": platform, "country_code": market,
            "currency": ccy, "subtotal_aed": money(subtotal), "discount_aed": money(discount),
            "shipping_aed": money(shipping), "tax_aed": money(vat), "total_aed": money(total_aed),
            "total_presentment": money(total_ccy), "financial_status": "paid",
            "landing_utm_source": metadata.get("utm_source"), "landing_utm_medium": metadata.get("utm_medium"),
            "landing_utm_campaign": metadata.get("utm_campaign"),
        }
        self.orders.append(order)
        for i, (p, qty) in enumerate(lines):
            self.order_lines.append({"order_line_id": f"{order_id}-{i + 1}", "order_id": order_id,
                                     "product_id": p["product_id"], "sku": p["sku"], "quantity": qty,
                                     "unit_price_aed": p["price_aed"]})
        # Stripe
        sc = self.stripe_customers[customer_id]
        pi = self.ids.stripe("pi")
        amount_minor = int(round(money(total_ccy) * 100))
        md = {"order_id": order_id, "order_placed_at": iso(ts), "platform": platform,
              **{k: v for k, v in metadata.items() if v}}
        self.payment_intents.append({"id": pi, "created": int(ts.timestamp()), "amount": amount_minor,
                                     "currency": ccy.lower(), "customer": sc["id"], "status": "succeeded",
                                     "metadata": json.dumps(md, sort_keys=True)})
        if self.rnd.random() < self.cfg["payments"]["failed_charge_rate"]:
            self.charges.append({"id": self.ids.stripe("ch"), "payment_intent": pi, "created": int(ts.timestamp()) - 40,
                                 "amount": amount_minor, "amount_refunded": 0, "currency": ccy.lower(),
                                 "customer": sc["id"], "status": "failed", "paid": False,
                                 "failure_code": "card_declined", "billing_country": market,
                                 "metadata": json.dumps(md, sort_keys=True)})
        ch = {"id": self.ids.stripe("ch"), "payment_intent": pi, "created": int(ts.timestamp()),
              "amount": amount_minor, "amount_refunded": 0, "currency": ccy.lower(), "customer": sc["id"],
              "status": "succeeded", "paid": True, "failure_code": None, "billing_country": market,
              "metadata": json.dumps(md, sort_keys=True)}
        self.charges.append(ch)
        order["_charge"] = ch
        self.truth_orders.append({"order_id": order_id, "created_at": iso(ts), "source_platform": platform,
                                  "total_aed": money(total_aed), **truth})
        return order

    def _web_order(self, v: Visitor, ts: datetime):
        cap = self.cfg["checkout_capture"]
        win = timedelta(days=cap["cookie_window_days"])
        cookie = v.cookie if v.cookie and ts - v.cookie["ts"] <= win else None
        md = {}
        if cookie and self.rnd.random() < cap["utm_and_click_id_capture_rate"]:
            md = {k: cookie.get(k) for k in ("utm_source", "utm_medium", "utm_campaign", "utm_content", "gclid", "fbclid")}
        if self.rnd.random() < cap["ga_client_id_capture_rate"]:
            md["ga_client_id"] = v.visitor_id
        tt = v.truth_touch if v.truth_touch and ts - v.truth_touch["ts"] <= win else None
        truth = {"true_channel": tt["channel"] if tt else "direct",
                 "true_campaign_id": tt["campaign_id"] if tt else None}
        new_customer = v.customer_id is None
        if new_customer:
            v.customer_id = self._customer(ts, v.market, v.city, "web", truth)
        truth["is_new_customer"] = new_customer
        order = self._create_order(ts, v.customer_id, v.market, "web", md, truth)
        # GA4 purchase event
        if self.rnd.random() < cap["ga4_purchase_event_capture_rate"]:
            d = ts.astimezone(self.tz).date()
            self._ga4_event("purchase", ts, ecommerce={
                "transaction_id": order["order_id"],
                "purchase_revenue": order["total_presentment"],
                "purchase_revenue_in_usd": money(self.to_usd(order["total_aed"], "AED", d)),
                "total_item_quantity": sum(1 for l in self.order_lines if l["order_id"] == order["order_id"]),
            }, extra_params={"currency": order["currency"], "transaction_id": order["order_id"]})
        self._platform_claims(v, ts, order)

    def _platform_claims(self, v: Visitor, ts: datetime, order: dict):
        pc = self.cfg["platform_claims"]
        d = ts.astimezone(self.tz).date()
        g = [c for c in v.google_clicks if timedelta(0) <= ts - c[0] <= timedelta(days=pc["google_ads"]["click_window_days"])]
        if g:
            cts, ad, acct_day = g[-1]
            self.claims.append({"platform": "google_ads", "date": acct_day, "ad_id": ad.ad_id, "conversions": 1.0,
                                "value": self.convert(order["total_aed"], "AED", "AED", d), "order_id": order["order_id"],
                                "basis": "click"})
        m = [c for c in v.meta_clicks if timedelta(0) <= ts - c[0] <= timedelta(days=pc["meta_ads"]["click_window_days"])]
        if m:
            cts, ad, acct_day = m[-1]
            self.claims.append({"platform": "meta_ads", "date": acct_day, "ad_id": ad.ad_id, "conversions": 1.0,
                                "value": self.convert(order["total_aed"], "AED", "USD", d), "order_id": order["order_id"],
                                "basis": "click"})
        elif self.rnd.random() < pc["meta_ads"]["view_through_claim_rate"]:
            c = self.by_id[pc["meta_ads"]["view_through_campaign_id"]]
            ad = self.rnd.choices(c["ads"], [a.weight for a in c["ads"]])[0]
            self.claims.append({"platform": "meta_ads", "date": self.local_date(ts, "meta_ads"), "ad_id": ad.ad_id,
                                "conversions": 1.0, "value": self.convert(order["total_aed"], "AED", "USD", d),
                                "order_id": order["order_id"], "basis": "view"})

    # ------------------------------------------------------------------ app
    def _install(self, ts: datetime, c: dict | None, ad: Ad | None, click_ts: datetime | None, os_: str | None = None):
        if ts >= self.cutoff:
            return
        app = self.cfg["app"]
        if c is not None:
            os_ = "ios" if self.rnd.random() < app["ios_share_of_paid_installs"][c["platform"]] else "android"
            market = c["market"] if c["market"] != "ALL" else ("AE" if self.rnd.random() < 0.62 else "SA")
            acct_day = self.local_date(click_ts, c["platform"])
            self._daily_rows[(c["platform"], acct_day, ad.ad_id)]["installs_true"] += 1
        else:
            market = "AE" if self.rnd.random() < 0.62 else "SA"
        af_id = self.ids.appsflyer_id()
        attributed = c is not None and not (os_ == "ios" and self.rnd.random() < app["ios_att_unattributed_share"])
        media_source = {"google_ads": "googleadwords_int", "meta_ads": "Facebook Ads",
                        "apple_search_ads": "Apple Search Ads"}.get(c["platform"]) if attributed else "organic"
        di = (ts.astimezone(self.tz).date() - self.start).days
        row = {
            "appsflyer_id": af_id, "install_time": ts.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S"),
            "attributed_touch_type": "click" if attributed else None,
            "attributed_touch_time": click_ts.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S") if attributed else None,
            "media_source": media_source,
            "channel": ({"google_ads": "ACI_Search", "meta_ads": "Instagram", "apple_search_ads": "None"}[c["platform"]] if attributed else None),
            "campaign": self.campaign_name(c, di) if attributed else None,
            "campaign_id": c["campaign_id"] if attributed else None,
            "adset": ad.ad_group_name if attributed else None,
            "adset_id": ad.ad_group_id if attributed else None,
            "ad_id": ad.ad_id if attributed else None,
            "platform": os_, "country_code": market,
            "app_id": "id6470001234" if os_ == "ios" else "com.wadiandweft.app",
            "is_retargeting": False, "customer_user_id": None,
        }
        self.installs.append(row)
        self.app_users.append({"row": row, "ts": ts, "market": market, "os": os_,
                               "true_channel": c["platform"] if c else "organic_app",
                               "true_campaign_id": c["campaign_id"] if c else None})

    def _organic_installs(self, d: date):
        for os_, n in self.cfg["app"]["organic_installs_per_day"].items():
            for _ in range(int(self.np.poisson(n))):
                self._install(self.rand_ts(d), None, None, None, os_)

    def _inapp(self, u, name, ts, revenue=None, currency=None, order_id=None):
        r = u["row"]
        self.inapp_events.append({
            "appsflyer_id": r["appsflyer_id"], "event_time": ts.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S"),
            "event_name": name, "event_revenue": revenue, "event_revenue_currency": currency,
            "event_value": json.dumps({"af_order_id": order_id}) if order_id else None,
            "install_time": r["install_time"], "media_source": r["media_source"], "campaign": r["campaign"],
            "campaign_id": r["campaign_id"], "platform": r["platform"], "country_code": r["country_code"],
            "customer_user_id": r["customer_user_id"],
        })

    def _app_purchases(self):
        app = self.cfg["app"]
        for u in self.app_users:
            if self.rnd.random() >= app["registration_rate"]:
                continue
            reg_ts = u["ts"] + timedelta(hours=float(self.np.uniform(0.1, 24 * app["registration_lag_days_max"])))
            if reg_ts >= self.cutoff:
                continue
            truth = {"true_channel": u["true_channel"], "true_campaign_id": u["true_campaign_id"]}
            cid = self._customer(reg_ts, u["market"], self.rnd.choice(self.cfg["markets"][u["market"]]["cities"]),
                                 u["os"], truth)
            u["row"]["customer_user_id"] = str(cid)
            self._inapp(u, "af_complete_registration", reg_ts)
            if self.rnd.random() >= app["first_purchase_rate_30d"]:
                continue
            t = reg_ts + timedelta(days=float(self.np.uniform(0, 30)))
            first = True
            while t < self.cutoff:
                md = {"appsflyer_id": u["row"]["appsflyer_id"]}
                order = self._create_order(t, cid, u["market"], u["os"], md, {**truth, "is_new_customer": first})
                if self.rnd.random() < app["purchase_event_capture_rate"]:
                    self._inapp(u, "af_purchase", t, order["total_presentment"], order["currency"], order["order_id"])
                first = False
                if self.rnd.random() >= app["repeat_purchase_rate_per_month"] * 3:
                    break
                t = t + timedelta(days=float(self.np.uniform(5, 60)))

    # ------------------------------------------------------------------ refunds, disputes
    def _payments_aftermath(self):
        p = self.cfg["payments"]
        lo, hi = p["refund_lag_days"]
        by_order = {o["order_id"]: o for o in self.orders}
        for o in self.orders:
            ch = o["_charge"]
            if self.rnd.random() < p["refund_rate"]:
                ts = datetime.fromtimestamp(ch["created"], UTC) + timedelta(days=float(self.np.uniform(lo, hi)))
                if ts < self.cutoff:
                    full = self.rnd.random() >= p["partial_refund_share"]
                    amt = ch["amount"] if full else int(ch["amount"] * self.np.uniform(0.3, 0.7))
                    self.refunds.append({"id": self.ids.stripe("re"), "charge": ch["id"],
                                         "payment_intent": ch["payment_intent"], "amount": amt,
                                         "currency": ch["currency"], "created": int(ts.timestamp()),
                                         "status": "succeeded", "reason": self.rnd.choice(["requested_by_customer", "duplicate", None])})
                    ch["amount_refunded"] = amt
                    o["financial_status"] = "refunded" if full else "partially_refunded"
            elif self.rnd.random() < p["dispute_rate"]:
                ts = datetime.fromtimestamp(ch["created"], UTC) + timedelta(days=float(self.np.uniform(10, 40)))
                if ts < self.cutoff:
                    self.disputes.append({"id": self.ids.stripe("dp"), "charge": ch["id"],
                                          "payment_intent": ch["payment_intent"], "amount": ch["amount"],
                                          "currency": ch["currency"], "created": int(ts.timestamp()),
                                          "reason": self.rnd.choice(["fraudulent", "product_not_received"]),
                                          "status": self.rnd.choice(["needs_response", "won", "lost"])})

    # ------------------------------------------------------------------ write
    def write(self):
        o = self.out
        # storefront
        write_csv(o / "shop/products.csv", self.products, list(self.products[0].keys()))
        write_csv(o / "shop/customers.csv", list(self.customers.values()), list(next(iter(self.customers.values())).keys()))
        ofields = [k for k in self.orders[0].keys() if not k.startswith("_")]
        write_csv(o / "shop/orders.csv", self.orders, ofields)
        write_csv(o / "shop/order_lines.csv", self.order_lines, list(self.order_lines[0].keys()))
        # stripe (API object shape, flattened the way Fivetran lands it)
        sc = [{"id": v["id"], "created": v["created"], "email": v["email"], "address_country": v["address_country"],
               "metadata": v["metadata"]} for v in self.stripe_customers.values()]
        write_csv(o / "stripe/customers.csv", sc, list(sc[0].keys()))
        write_csv(o / "stripe/payment_intents.csv", self.payment_intents, list(self.payment_intents[0].keys()))
        write_csv(o / "stripe/charges.csv", self.charges, list(self.charges[0].keys()))
        write_csv(o / "stripe/refunds.csv", self.refunds, ["id", "charge", "payment_intent", "amount", "currency", "created", "status", "reason"])
        write_csv(o / "stripe/disputes.csv", self.disputes, ["id", "charge", "payment_intent", "amount", "currency", "created", "reason", "status"])
        self._write_ads()
        # appsflyer raw data reports
        write_csv(o / "appsflyer/installs.csv", self.installs, list(self.installs[0].keys()))
        write_csv(o / "appsflyer/in_app_events.csv", self.inapp_events, list(self.inapp_events[0].keys()))
        # ga4 export, one file per daily table
        for day, evs in sorted(self.ga4_events.items()):
            p = o / f"ga4/events_{day}.ndjson.gz"
            p.parent.mkdir(parents=True, exist_ok=True)
            # mtime=0 keeps the gzip bytes identical between runs with the same seed
            with open(p, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz, \
                    io.TextIOWrapper(gz, encoding="utf-8") as f:
                for e in sorted(evs, key=lambda x: x["event_timestamp"]):
                    f.write(json.dumps(e, separators=(",", ":")) + "\n")
        # seeds
        fx = [{"rate_date": d.isoformat(), "currency": c, "units_per_usd": round(r[c], 6)}
              for d, r in sorted(self.fx.items()) for c in ("AED", "SAR", "USD")]
        write_csv(o / "seeds/fx_rates_daily.csv", fx, ["rate_date", "currency", "units_per_usd"])
        self._write_truth()

    def _week_start(self, d: date) -> date:
        return d - timedelta(days=d.weekday())

    def _write_ads(self):
        o = self.out
        claims = defaultdict(lambda: [0.0, 0.0])
        for c in self.claims:
            k = (c["platform"], c["date"], c["ad_id"])
            claims[k][0] += c["conversions"]
            claims[k][1] += c["value"]
        pc = self.cfg["platform_claims"]
        rows_by = defaultdict(list)
        for key, r in sorted(self._daily_rows.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
            plat, d, ad_id = key
            camp = self.by_id[r["campaign_id"]]
            clicks = r["clicks"]
            impressions = int(round(clicks / max(1e-6, r["ctr"] * float(self.np.lognormal(0, 0.1)))))
            conv, val = claims.get(key, [0.0, 0.0])
            if camp["objective"] == "app":
                infl = pc["installs"][f"{plat}_inflation"]
                conv = r["installs_true"] * infl
                val = 0.0
            if plat == "google_ads":
                conv *= (1 + pc["google_ads"]["modelled_uplift"]) if camp["objective"] == "web" else 1.0
                val *= (1 + pc["google_ads"]["modelled_uplift"]) if camp["objective"] == "web" else 1.0
            rows_by[(plat, self._week_start(d))].append({**r, "date": d.isoformat(), "impressions": impressions,
                                                          "cost": money(r["cost"]), "conversions": round(conv, 2),
                                                          "conversion_value": money(val)})
        for (plat, wk), rows in sorted(rows_by.items()):
            end = wk + timedelta(days=6)
            if plat == "google_ads":
                cur = self.account(plat)["currency"]
                out = [{"Day": r["date"], "Campaign ID": r["campaign_id"], "Campaign": r["campaign_name"],
                        "Campaign type": r["campaign_type"], "Ad group ID": r["ad_group_id"], "Ad group": r["ad_group_name"],
                        "Ad ID": r["ad_id"], "Currency code": cur, "Impr.": r["impressions"], "Clicks": r["clicks"],
                        "Cost": f"{r['cost']:.2f}", "Conversions": f"{r['conversions']:.2f}",
                        "Conv. value": f"{r['conversion_value']:.2f}"} for r in rows]
                title = ["Ad report", f"\"{wk.strftime('%B %-d, %Y')} - {end.strftime('%B %-d, %Y')}\""]
                write_csv(o / f"google_ads/ad_report_{wk.isoformat()}.csv", out, list(out[0].keys()), title_rows=title)
            elif plat == "meta_ads":
                out = [{"Reporting starts": wk.isoformat(), "Reporting ends": end.isoformat(), "Day": r["date"],
                        "Campaign name": r["campaign_name"], "Campaign ID": r["campaign_id"], "Ad set name": r["ad_group_name"],
                        "Ad set ID": r["ad_group_id"], "Ad name": r["ad_name"], "Ad ID": r["ad_id"], "Currency": "USD",
                        "Amount spent (USD)": f"{r['cost']:.2f}", "Impressions": r["impressions"], "Link clicks": r["clicks"],
                        "Purchases": int(round(r["conversions"])) if self.by_id[r["campaign_id"]]["objective"] == "web" else 0,
                        "Purchases conversion value": f"{r['conversion_value']:.2f}",
                        "App installs": int(round(r["conversions"])) if self.by_id[r["campaign_id"]]["objective"] == "app" else 0,
                        "Attribution setting": "7-day click or 1-day view"} for r in rows]
                p = o / f"meta_ads/meta_ads_export_{wk.isoformat()}.csv"
                write_csv(p, out, list(out[0].keys()))
                week_no = (wk - self._week_start(self.start)).days // 7
                if week_no == self.cfg["exports"]["duplicate_meta_export_week"]:
                    write_csv(o / f"meta_ads/meta_ads_export_{wk.isoformat()} (1).csv", out, list(out[0].keys()))
            else:
                # Apple Search Ads reports at ad group level and the export has no ad column,
                # so sum the simulated ads into one row per date and ad group.
                agg = {}
                for r in rows:
                    k = (r["date"], r["ad_group_id"])
                    if k not in agg:
                        agg[k] = {**r, "cost": 0.0, "impressions": 0, "clicks": 0, "conversions": 0.0}
                    a = agg[k]
                    a["cost"] += r["cost"]
                    a["impressions"] += r["impressions"]
                    a["clicks"] += r["clicks"]
                    a["conversions"] += r["conversions"]
                out = [{"Date": r["date"], "Campaign ID": r["campaign_id"], "Campaign Name": r["campaign_name"],
                        "Ad Group ID": r["ad_group_id"], "Ad Group Name": r["ad_group_name"], "Currency": "USD",
                        "Spend": f"{r['cost']:.2f}", "Impressions": r["impressions"], "Taps": r["clicks"],
                        "Installs": int(round(r["conversions"]))} for r in agg.values()]
                write_csv(o / f"apple_search_ads/asa_report_{wk.isoformat()}.csv", out, list(out[0].keys()))
        # Google Ads click view, weekly like the other exports
        cv = defaultdict(list)
        for r in self.click_view:
            cv[self._week_start(date.fromisoformat(r["click_date"]))].append(r)
        for wk, rows in sorted(cv.items()):
            write_csv(o / f"google_ads/click_view_{wk.isoformat()}.csv", rows, list(rows[0].keys()))

    def _write_truth(self):
        o = self.out / "_truth"
        write_csv(o / "orders_truth.csv", self.truth_orders, list(self.truth_orders[0].keys()))
        # headline numbers the warehouse should reproduce
        claims_by = defaultdict(lambda: {"conversions": 0.0, "value": 0.0, "orders": set()})
        for c in self.claims:
            claims_by[c["platform"]]["conversions"] += c["conversions"]
            claims_by[c["platform"]]["value"] += c["value"]
            claims_by[c["platform"]]["orders"].add(c["order_id"])
        web_orders = [x for x in self.orders if x["source_platform"] == "web"]
        refunded = {r["payment_intent"]: r["amount"] for r in self.refunds}
        g = claims_by["google_ads"]
        m = claims_by["meta_ads"]
        both = g["orders"] & m["orders"]
        summary = {
            "note": "SYNTHETIC. These are properties of the simulation, not business findings.",
            "window": {"start": self.days[0].isoformat(), "end": self.days[-1].isoformat()},
            "customers": len(self.customers),
            "orders_total": len(self.orders),
            "orders_web": len(web_orders),
            "orders_app": len(self.orders) - len(web_orders),
            "refunds": len(self.refunds),
            "disputes": len(self.disputes),
            "installs_total": len(self.installs),
            "installs_paid_true": sum(1 for u in self.app_users if u["true_campaign_id"]),
            "installs_attributed_by_appsflyer": sum(1 for i in self.installs if i["media_source"] != "organic"),
            "ga4_events": sum(len(v) for v in self.ga4_events.values()),
            "web_orders_claimed_by_google_observed": len(g["orders"]),
            "web_orders_claimed_by_meta": len(m["orders"]),
            "web_orders_claimed_by_both": len(both),
            "web_orders_with_any_paid_claim": len(g["orders"] | m["orders"]),
            "true_paid_web_orders": sum(1 for t in self.truth_orders if t["source_platform"] == "web"
                                        and t["true_channel"] in ("google_ads", "meta_ads")),
            "google_modelled_uplift": self.cfg["platform_claims"]["google_ads"]["modelled_uplift"],
            "web_order_revenue_aed_gross": money(sum(x["total_aed"] for x in web_orders)),
            "true_orders_by_channel": dict(sorted(
                {ch: sum(1 for t in self.truth_orders if t["true_channel"] == ch)
                 for ch in {t["true_channel"] for t in self.truth_orders}}.items())),
            "spend_by_platform_account_ccy": {p: money(sum(r["cost"] for k, r in self._daily_rows.items() if k[0] == p))
                                              for p in ("google_ads", "meta_ads", "apple_search_ads")},
        }
        summary["over_reporting_ratio_web_orders"] = round(
            (len(g["orders"]) * (1 + summary["google_modelled_uplift"]) + len(m["orders"]))
            / max(1, summary["true_paid_web_orders"]), 3)
        (o / "summary.json").write_text(json.dumps(summary, indent=2))
        self.summary = summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(Path(__file__).with_name("config.yaml")))
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "data"))
    a = ap.parse_args()
    cfg = yaml.safe_load(Path(a.config).read_text())
    g = Generator(cfg, Path(a.out))
    g.simulate()
    g.write()
    print(json.dumps(g.summary, indent=2))


if __name__ == "__main__":
    main()
