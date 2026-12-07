"""Streamlit dashboard over the warehouse marts: what the ad platforms claim vs what Stripe verifies.

    pip install -r requirements.txt -r requirements-dashboard.txt
    dbt build                                   # builds warehouse/analytics.duckdb
    streamlit run dashboard/app.py

Reads the marts read-only. The ratios use the same definitions as the MetricFlow metrics in
models/marts/_semantic_layer.yml. All data is SYNTHETIC: every number is a property of the
simulation, not a business finding.
"""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import altair as alt
import duckdb
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / os.environ.get("WW_DUCKDB_DIR", "warehouse") / "analytics.duckdb"

CLAIMED, VERIFIED = "#e8590c", "#1c7ed6"
LABELS = {
    "google_ads": "Google Ads",
    "meta_ads": "Meta",
    "apple_search_ads": "Apple Search Ads",
    "email": "Email",
    "organic_search": "Organic search",
    "organic_social": "Organic social",
    "organic_app": "Organic app",
    "referral": "Referral",
    "direct": "Direct",
    "other_tagged": "Other tagged",
    "unattributed": "Unattributed",
}
WEB_AD_CHANNELS = ("google_ads", "meta_ads")
PAID = ("google_ads", "meta_ads", "apple_search_ads")

st.set_page_config(page_title="Marketing measurement dashboard (synthetic)", layout="wide")


@st.cache_data(show_spinner=False)
def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    # a short read-only connection per query, so a dbt build can still write between reruns
    with duckdb.connect(str(DB), read_only=True) as con:
        return con.execute(sql, list(params)).df()


def label(series: pd.Series) -> pd.Series:
    return series.map(lambda c: LABELS.get(c, c))


def ratio(num: float, den: float) -> float | None:
    return num / den if den else None


def fmt_aed(x: float) -> str:
    # short enough for a metric tile; the exact value is in the tooltip
    if abs(x) >= 1e6:
        return f"AED {x / 1e6:.2f}M"
    if abs(x) >= 1e3:
        return f"AED {x / 1e3:.0f}k"
    return f"AED {x:,.0f}"


if not DB.exists():
    st.error(f"No warehouse found at {DB}. Run `dbt build` first (see the README).")
    st.stop()

# ------------------------------------------------------------------ filters
bounds = query("select min(date_day) as lo, max(date_day) as hi from marts.fct_channel_reconciliation")
lo, hi = bounds.lo[0].date(), bounds.hi[0].date()

st.title("Marketing measurement: platform claims vs Stripe")
st.caption(
    "Wadi & Weft is a fictional retailer and every row is synthetic, so every number here is a property "
    "of the simulation, not a business finding. Source: the dbt marts in `warehouse/analytics.duckdb`."
)

with st.sidebar:
    st.header("Filters")
    picked = st.date_input("Dates", value=(lo, hi), min_value=lo, max_value=hi)
    start, end = (picked if isinstance(picked, tuple) and len(picked) == 2 else (lo, hi))
    st.caption(
        "Spend and platform claims sit on each ad account's own date (Dubai, Los Angeles or UTC); "
        "orders sit on the Dubai date. Compare ranges of a week or more."
    )
    st.divider()
    st.markdown(
        "**Definitions** (as in the semantic layer)\n\n"
        "- Over-reporting ratio: web purchases the platforms claim ÷ Stripe-verified web orders "
        "tied to Google or Meta\n"
        "- Verified ROAS: Stripe net revenue of web orders ÷ web campaign spend\n"
        "- Platform ROAS: revenue the platform claims ÷ web campaign spend\n"
        "- CAC: all spend ÷ customers whose first order is tied to the channel"
    )

params = (start, end)

# ------------------------------------------------------------------ data
rec = query(
    """
    select channel,
        sum(spend_aed) as spend_aed,
        sum(web_spend_aed) as web_spend_aed,
        sum(platform_reported_web_purchases) as claimed_purchases,
        sum(platform_reported_web_revenue_aed) as claimed_revenue_aed,
        sum(verified_web_orders) as verified_web_orders,
        sum(verified_web_net_revenue_aed) as verified_web_revenue_aed,
        sum(verified_net_revenue_aed) as verified_net_revenue_aed,
        sum(verified_new_customers) as new_customers,
        sum(platform_reported_installs) as platform_installs,
        sum(appsflyer_attributed_installs) as appsflyer_installs
    from marts.fct_channel_reconciliation
    where date_day between ? and ?
    group by channel
    """,
    params,
).astype({c: float for c in [
    "spend_aed", "web_spend_aed", "claimed_purchases", "claimed_revenue_aed", "verified_web_orders",
    "verified_web_revenue_aed", "verified_net_revenue_aed", "new_customers", "platform_installs",
    "appsflyer_installs"]}).set_index("channel")

web_ads = rec.loc[rec.index.intersection(WEB_AD_CHANNELS)]

# ------------------------------------------------------------------ KPIs
k = st.columns(3) + st.columns(3)  # two rows of three, so AED values aren't truncated
k[0].metric("Ad spend", fmt_aed(rec.spend_aed.sum()), help=f"AED {rec.spend_aed.sum():,.2f}, all platforms")
k[1].metric("Stripe revenue", fmt_aed(rec.verified_net_revenue_aed.sum()),
            help=f"AED {rec.verified_net_revenue_aed.sum():,.2f} net of refunds, all orders and channels")
k[2].metric("Claimed revenue", fmt_aed(rec.claimed_revenue_aed.sum()),
            help=f"AED {rec.claimed_revenue_aed.sum():,.2f} that Google and Meta claim for web campaigns")
over = ratio(web_ads.claimed_purchases.sum(), web_ads.verified_web_orders.sum())
k[3].metric("Over-reporting", f"{over:.3f}x" if over else "n/a",
            help="The simulation built in 1.547 over the whole window")
v_roas = ratio(web_ads.verified_web_revenue_aed.sum(), web_ads.web_spend_aed.sum())
p_roas = ratio(web_ads.claimed_revenue_aed.sum(), web_ads.web_spend_aed.sum())
k[4].metric("Verified ROAS", f"{v_roas:.2f}" if v_roas else "n/a", help="Google and Meta web campaigns")
k[5].metric("Platform ROAS", f"{p_roas:.2f}" if p_roas else "n/a",
            delta=f"{p_roas - v_roas:+.2f} vs verified" if p_roas and v_roas else None, delta_color="inverse")

st.divider()

# ------------------------------------------------------------------ claims vs verified, ROAS
left, right = st.columns(2)

with left:
    st.subheader("Web purchases: claimed vs verified")
    d = web_ads.reset_index()
    d["Channel"] = label(d.channel)
    long = d.melt(id_vars="Channel", value_vars=["claimed_purchases", "verified_web_orders"],
                  var_name="measure", value_name="Purchases")
    long["measure"] = long.measure.map({"claimed_purchases": "Platform claims", "verified_web_orders": "Stripe verified"})
    chart = alt.Chart(long).mark_bar().encode(
        x=alt.X("measure:N", title=None, axis=None),
        y=alt.Y("Purchases:Q"),
        color=alt.Color("measure:N", scale=alt.Scale(domain=["Platform claims", "Stripe verified"], range=[CLAIMED, VERIFIED]),
                        legend=alt.Legend(orient="top", title=None)),
        column=alt.Column("Channel:N", title=None, header=alt.Header(labelFontSize=13)),
        tooltip=["Channel", "measure", alt.Tooltip("Purchases:Q", format=",.0f")],
    ).properties(width=170, height=260)
    st.altair_chart(chart)
    ratios = (d.claimed_purchases / d.verified_web_orders.where(d.verified_web_orders > 0)).round(2)
    st.caption(" · ".join(f"{c}: {r:.2f}x" for c, r in zip(d.Channel, ratios)) +
               ". Both platforms claim some of the same orders, so their claims add up to more than the orders that exist.")

with right:
    st.subheader("ROAS: what the platform says vs Stripe")
    d = web_ads.reset_index()
    d["Channel"] = label(d.channel)
    d["Platform ROAS"] = d.claimed_revenue_aed / d.web_spend_aed
    d["Verified ROAS"] = d.verified_web_revenue_aed / d.web_spend_aed
    long = d.melt(id_vars="Channel", value_vars=["Platform ROAS", "Verified ROAS"], var_name="measure", value_name="ROAS")
    chart = alt.Chart(long).mark_bar().encode(
        x=alt.X("measure:N", title=None, axis=None),
        y=alt.Y("ROAS:Q", title="AED revenue per AED spent"),
        color=alt.Color("measure:N", scale=alt.Scale(domain=["Platform ROAS", "Verified ROAS"], range=[CLAIMED, VERIFIED]),
                        legend=alt.Legend(orient="top", title=None)),
        column=alt.Column("Channel:N", title=None, header=alt.Header(labelFontSize=13)),
        tooltip=["Channel", "measure", alt.Tooltip("ROAS:Q", format=".2f")],
    ).properties(width=170, height=260)
    st.altair_chart(chart)
    st.caption("Web campaigns only. Verified revenue is Stripe's, net of refunds.")

st.divider()

# ------------------------------------------------------------------ weekly trend
st.subheader("Weekly spend and verified net revenue, paid channels")
weekly = query(
    """
    select d.week_start_date as week, r.channel,
        sum(r.spend_aed) as spend, sum(r.verified_net_revenue_aed) as revenue
    from marts.fct_channel_reconciliation as r
    inner join marts.dim_date as d on d.date_day = r.date_day
    where r.date_day between ? and ? and r.channel in ('google_ads', 'meta_ads', 'apple_search_ads')
    group by 1, 2 order by 1, 2
    """,
    params,
)
weekly["Channel"] = label(weekly.channel)
weekly = weekly.astype({"spend": float, "revenue": float})
long = weekly.melt(id_vars=["week", "Channel"], value_vars=["spend", "revenue"], var_name="measure", value_name="AED")
long["measure"] = long.measure.map({"spend": "Spend", "revenue": "Verified net revenue"})
chart = alt.Chart(long).mark_line(point=True).encode(
    x=alt.X("week:T", title="Week starting", axis=alt.Axis(format="%d %b", labelAngle=0, tickCount={"interval": "week", "step": 2})),
    y=alt.Y("AED:Q", title="AED"),
    color=alt.Color("Channel:N", legend=alt.Legend(orient="top", title=None)),
    strokeDash=alt.StrokeDash("measure:N", legend=None,
                              scale=alt.Scale(domain=["Spend", "Verified net revenue"], range=[[5, 4], [1, 0]])),
    tooltip=[alt.Tooltip("week:T", title="Week"), "Channel", "measure", alt.Tooltip("AED:Q", format=",.0f")],
).properties(height=300)
st.altair_chart(chart, use_container_width=True)
st.caption("Solid lines: verified net revenue. Dashed lines: spend. All of each channel's spend and orders, "
           "web and app. The first and last weeks are partial.")

st.divider()

# ------------------------------------------------------------------ CAC and campaigns
# CAC gets the narrow column; the campaign table gets the full width below it so no column is cut off
left, _ = st.columns([2, 1])

with left:
    st.subheader("Cost per new customer")
    d = rec.loc[rec.index.intersection(PAID)].reset_index()
    d["Channel"] = label(d.channel)
    d["CAC (AED)"] = d.spend_aed / d.new_customers.where(d.new_customers > 0)
    chart = alt.Chart(d).mark_bar(color="#495057").encode(
        x=alt.X("CAC (AED):Q"),
        y=alt.Y("Channel:N", sort="-x", title=None),
        tooltip=["Channel", alt.Tooltip("CAC (AED):Q", format=",.0f"), alt.Tooltip("new_customers:Q", title="New customers", format=",.0f")],
    ).properties(height=160)
    st.altair_chart(chart, use_container_width=True)
    st.caption("All of the channel's spend, web and app, over customers whose first order it brought.")

st.divider()
st.subheader("Web campaigns")
camp = query(
    """
    with spend as (
        select platform, campaign_id, sum(spend_aed) as spend
        from marts.fct_ad_spend_daily
        where campaign_objective = 'web' and date_day between ? and ?
        group by 1, 2
    ),
    claimed as (
        select platform, campaign_id, sum(platform_reported_purchases) as claimed,
            sum(platform_reported_purchase_value_aed) as claimed_revenue
        from marts.fct_platform_reported_conversions
        where campaign_objective = 'web' and date_day between ? and ?
        group by 1, 2
    ),
    verified as (
        select channel as platform, campaign_id, count(*) as verified, sum(net_amount_aed) as revenue
        from marts.fct_orders
        where order_platform = 'web' and campaign_id is not null and order_date between ? and ?
        group by 1, 2
    )
    select s.platform, c.campaign_name, s.spend, cl.claimed, coalesce(v.verified, 0) as verified,
        cl.claimed_revenue / nullif(s.spend, 0) as platform_roas,
        coalesce(v.revenue, 0) / nullif(s.spend, 0) as verified_roas
    from spend as s
    left join claimed as cl using (platform, campaign_id)
    left join verified as v using (platform, campaign_id)
    left join marts.dim_campaign as c
        on c.platform = s.platform and c.campaign_id = s.campaign_id and c.is_current_name
    order by platform_roas - verified_roas desc
    """,
    params * 3,
)
camp["platform"] = label(camp.platform)
st.dataframe(
    camp.rename(columns={
        "platform": "Platform", "campaign_name": "Campaign", "spend": "Spend (AED)",
        "claimed": "Claimed purchases", "verified": "Verified orders",
        "platform_roas": "Platform ROAS", "verified_roas": "Verified ROAS"}),
    hide_index=True, use_container_width=True,
    column_config={
        "Spend (AED)": st.column_config.NumberColumn(format="%,.0f"),
        "Claimed purchases": st.column_config.NumberColumn(format="%,.0f"),
        "Platform ROAS": st.column_config.NumberColumn(format="%.2f"),
        "Verified ROAS": st.column_config.NumberColumn(format="%.2f"),
    },
)
st.caption("Sorted by how far the platform's ROAS sits above the verified one. Campaigns are keyed on id, "
           "so the renamed Google brand campaign is one row under its current name.")

st.divider()

# ------------------------------------------------------------------ matching and installs
left, right = st.columns(2)

with left:
    st.subheader("How orders were tied to a channel")
    m = query(
        """
        select case when order_platform = 'web' then 'Web' else 'App' end as surface,
            match_method, count(*) as orders
        from marts.fct_orders
        where order_date between ? and ?
        group by 1, 2
        """,
        params,
    )
    chart = alt.Chart(m).mark_bar().encode(
        x=alt.X("orders:Q", title="Orders", stack="zero"),
        y=alt.Y("surface:N", title=None, sort=["Web", "App"], axis=alt.Axis(labelFontSize=12)),
        color=alt.Color("match_method:N", title="Match method",
                        legend=alt.Legend(orient="bottom", columns=3, labelLimit=0)),
        tooltip=["surface", "match_method", alt.Tooltip("orders:Q", format=",")],
    ).properties(height=alt.Step(48))
    st.altair_chart(chart, use_container_width=True)
    st.caption("ga_client_id: GA4's visit history decided. gclid, fbclid, utm: the checkout data agreed. "
               "appsflyer_id: app orders tied through the install.")

with right:
    st.subheader("App installs: platform vs AppsFlyer")
    d = rec.loc[rec.index.intersection(PAID)].reset_index()
    d["Channel"] = label(d.channel)
    long = d.melt(id_vars="Channel", value_vars=["platform_installs", "appsflyer_installs"], var_name="measure", value_name="Installs")
    long["measure"] = long.measure.map({"platform_installs": "Platform reports", "appsflyer_installs": "AppsFlyer attributes"})
    chart = alt.Chart(long).mark_bar().encode(
        x=alt.X("Installs:Q"),
        y=alt.Y("measure:N", title=None, axis=None),
        row=alt.Row("Channel:N", title=None, header=alt.Header(labelAngle=0, labelAlign="left")),
        color=alt.Color("measure:N", scale=alt.Scale(domain=["Platform reports", "AppsFlyer attributes"],
                        range=[CLAIMED, VERIFIED]), legend=alt.Legend(orient="bottom", title=None)),
        tooltip=["Channel", "measure", alt.Tooltip("Installs:Q", format=",.0f")],
    ).properties(height=50, width=380)
    st.altair_chart(chart)
    organic = rec.appsflyer_installs.get("organic_app", 0)
    st.caption(f"AppsFlyer counts {organic:,.0f} installs as organic in this range. In the simulation, 55% of paid "
               "iOS installs lose their attribution and land there.")

st.caption(f"Data window in the marts: {lo:%d %b %Y} to {hi:%d %b %Y}. Showing {start:%d %b %Y} to {end:%d %b %Y}.")
