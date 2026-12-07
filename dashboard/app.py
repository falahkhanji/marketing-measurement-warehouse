"""Marketing measurement dashboard (Streamlit) on the warehouse marts.

Run from the repo root after building the warehouse:
    pip install -r requirements-dashboard.txt
    streamlit run dashboard/app.py

All data is SYNTHETIC: Wadi & Weft is a fictional retailer and every number describes the
simulation, not a real business.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import queries as q  # noqa: E402

CLAIMED = "#a3a8b8"
VERIFIED = "#3a3fd8"
CHANNEL_COLORS = {
    "google_ads": "#3a3fd8",
    "meta_ads": "#b56d10",
    "apple_search_ads": "#2a9d8f",
}
CHANNEL_LABELS = {
    "google_ads": "Google Ads",
    "meta_ads": "Meta Ads",
    "apple_search_ads": "Apple Search Ads",
}
FONT = dict(family="IBM Plex Sans, system-ui, sans-serif", size=14, color="#161a2b")

st.set_page_config(page_title="Marketing measurement dashboard", layout="wide")


def layout(fig: go.Figure, height: int = 380, **kw) -> go.Figure:
    fig.update_layout(
        height=height,
        font=FONT,
        margin=dict(l=10, r=10, t=30, b=10),
        plot_bgcolor="white",
        paper_bgcolor="white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        **kw,
    )
    fig.update_xaxes(showgrid=False, linecolor="#dde0e8")
    fig.update_yaxes(gridcolor="#eef0f4", zeroline=False)
    return fig


def fmt_aed(x: float) -> str:
    if pd.isna(x):
        return "n/a"
    if abs(x) >= 1_000_000:
        return f"AED {x / 1_000_000:.2f}M"
    if abs(x) >= 10_000:
        return f"AED {x / 1_000:.0f}k"
    return f"AED {x:,.0f}"


def fmt_x(x: float, digits: int = 2) -> str:
    return "n/a" if pd.isna(x) else f"{x:.{digits}f}"


# A fresh read-only connection per run: results reflect the latest dbt build, and the file
# lock is released between runs so dbt can rebuild while the app is open.
try:
    con = q.connect()
except FileNotFoundError as exc:
    st.error(str(exc))
    st.stop()

lo, hi = q.date_bounds(con)
all_channels = con.execute(
    "select channel, channel_name from marts.dim_channel order by is_paid desc, channel"
).fetchdf()
name_of = dict(zip(all_channels.channel, all_channels.channel_name))

# ---------- Sidebar ----------
with st.sidebar:
    st.header("Filters")
    picked = st.date_input("Order and spend dates", value=(lo, hi), min_value=lo, max_value=hi)
    start, end = (picked if isinstance(picked, tuple) and len(picked) == 2 else (lo, hi))
    channels = st.multiselect(
        "Channels",
        options=list(all_channels.channel),
        default=list(all_channels.channel),
        format_func=lambda c: name_of.get(c, c),
    )
    st.caption(
        "Data is synthetic. Wadi & Weft is a fictional Dubai retailer; numbers describe the "
        "simulation, not a real business. Amounts in AED."
    )

if not channels:
    st.warning("Pick at least one channel.")
    st.stop()

summary = q.channel_summary(con, start, end, channels)
paid = summary[summary.is_paid]
web_paid = summary[summary.web_spend_aed > 0]

# ---------- Header and KPIs ----------
st.title("Marketing measurement dashboard")
st.markdown(
    "How much of the revenue Google and Meta claim did Stripe actually collect? "
    "Built on the dbt marts; metric definitions match the MetricFlow semantic layer. "
    ":orange-badge[Synthetic data]"
)

claimed = web_paid.claimed_web_purchases.sum()
verified = web_paid.verified_web_orders.sum()
web_spend = web_paid.web_spend_aed.sum()
k = st.columns(3) + st.columns(3)
k[0].metric("Ad spend", fmt_aed(paid.spend_aed.sum()))
k[1].metric("Stripe net revenue", fmt_aed(summary.verified_net_revenue_aed.sum()))
k[2].metric(
    "Over-reporting ratio",
    fmt_x(claimed / verified if verified else float("nan"), 3),
    help="Platform-reported web purchases ÷ Stripe-verified web orders, Google Ads and Meta.",
)
k[3].metric(
    "Platform ROAS (web)",
    fmt_x(web_paid.claimed_web_revenue_aed.sum() / web_spend if web_spend else float("nan")),
    help="Purchase value the platforms claim ÷ web campaign spend.",
)
k[4].metric(
    "Verified ROAS (web)",
    fmt_x(web_paid.verified_web_revenue_aed.sum() / web_spend if web_spend else float("nan")),
    help="Stripe net revenue of web orders attributed to the channel ÷ web campaign spend.",
)
k[5].metric(
    "CAC (paid)",
    fmt_aed(paid.spend_aed.sum() / paid.verified_new_customers.sum())
    if paid.verified_new_customers.sum()
    else "n/a",
    help="All paid spend ÷ new customers whose first order is attributed to a paid channel.",
)

tab_rec, tab_trend, tab_camp, tab_audit = st.tabs(
    ["Reconciliation", "Trend", "Campaigns", "Attribution audit"]
)

# ---------- Reconciliation ----------
with tab_rec:
    left, right = st.columns(2)
    with left:
        st.subheader("Claimed vs verified web orders")
        fig = go.Figure()
        labels = [CHANNEL_LABELS.get(c, c) for c in web_paid.channel]
        fig.add_bar(x=labels, y=web_paid.claimed_web_purchases, name="Platform-claimed",
                    marker_color=CLAIMED, text=web_paid.claimed_web_purchases.round(0),
                    texttemplate="%{text:,.0f}", textposition="outside")
        fig.add_bar(x=labels, y=web_paid.verified_web_orders, name="Stripe-verified",
                    marker_color=VERIFIED, text=web_paid.verified_web_orders,
                    texttemplate="%{text:,.0f}", textposition="outside")
        st.plotly_chart(layout(fig, barmode="group", yaxis_title="Orders"), width="stretch")
    with right:
        st.subheader("Platform vs verified ROAS")
        fig = go.Figure()
        fig.add_bar(x=labels, y=web_paid.platform_roas, name="Platform ROAS",
                    marker_color=CLAIMED, text=web_paid.platform_roas,
                    texttemplate="%{text:.2f}", textposition="outside")
        fig.add_bar(x=labels, y=web_paid.verified_roas, name="Verified ROAS",
                    marker_color=VERIFIED, text=web_paid.verified_roas,
                    texttemplate="%{text:.2f}", textposition="outside")
        st.plotly_chart(layout(fig, barmode="group", yaxis_title="Revenue ÷ web spend"),
                        width="stretch")

    left, right = st.columns(2)
    with left:
        st.subheader("Cost per new customer")
        cac = paid.dropna(subset=["cac_aed"]).sort_values("cac_aed")
        fig = go.Figure(go.Bar(
            x=cac.cac_aed, y=[CHANNEL_LABELS.get(c, c) for c in cac.channel], orientation="h",
            marker_color=[CHANNEL_COLORS.get(c, VERIFIED) for c in cac.channel],
            text=cac.cac_aed, texttemplate="AED %{text:,.0f}", textposition="outside"))
        fig.update_xaxes(range=[0, cac.cac_aed.max() * 1.25])
        st.plotly_chart(layout(fig, height=260, xaxis_title="AED per new customer"), width="stretch")
        st.caption("All of the channel's spend, web and app, over customers whose first order it brought.")
    with right:
        st.subheader("App installs: platform vs AppsFlyer")
        inst = paid[paid.claimed_installs > 0]
        labels_i = [CHANNEL_LABELS.get(c, c) for c in inst.channel]
        fig = go.Figure()
        fig.add_bar(y=labels_i, x=inst.claimed_installs, name="Platform reports", orientation="h",
                    marker_color=CLAIMED, text=inst.claimed_installs, texttemplate="%{text:,.0f}",
                    textposition="outside")
        fig.add_bar(y=labels_i, x=inst.appsflyer_installs, name="AppsFlyer attributes", orientation="h",
                    marker_color=VERIFIED, text=inst.appsflyer_installs, texttemplate="%{text:,.0f}",
                    textposition="outside")
        fig.update_xaxes(range=[0, inst.claimed_installs.max() * 1.2])
        st.plotly_chart(layout(fig, height=260, barmode="group", xaxis_title="Installs"), width="stretch")
        organic = summary.loc[summary.channel == "organic_app", "appsflyer_installs"].sum()
        st.caption(
            f"AppsFlyer counts {organic:,.0f} installs as organic in this range. In the simulation, "
            "55% of paid iOS installs lose their attribution and land there."
        )

    st.subheader("By channel")
    table = summary.assign(channel=summary.channel.map(name_of))[
        ["channel", "spend_aed", "claimed_web_purchases", "verified_web_orders",
         "over_reporting_ratio", "platform_roas", "verified_roas", "verified_orders",
         "verified_app_orders", "verified_net_revenue_aed", "verified_new_customers", "cac_aed"]
    ]
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={
            "channel": "Channel",
            "spend_aed": st.column_config.NumberColumn("Spend (AED)", format="%,.0f"),
            "claimed_web_purchases": st.column_config.NumberColumn("Claimed web", format="%,.0f"),
            "verified_web_orders": st.column_config.NumberColumn("Verified web", format="%,.0f"),
            "over_reporting_ratio": st.column_config.NumberColumn("Claimed ÷ verified", format="%.2f"),
            "platform_roas": st.column_config.NumberColumn("Platform ROAS", format="%.2f"),
            "verified_roas": st.column_config.NumberColumn("Verified ROAS", format="%.2f"),
            "verified_orders": st.column_config.NumberColumn("All orders", format="%,.0f"),
            "verified_app_orders": st.column_config.NumberColumn("App orders", format="%,.0f"),
            "verified_net_revenue_aed": st.column_config.NumberColumn("Net revenue (AED)", format="%,.0f"),
            "verified_new_customers": st.column_config.NumberColumn("New customers", format="%,.0f"),
            "cac_aed": st.column_config.NumberColumn("CAC (AED)", format="%,.0f"),
        },
    )
    st.caption(
        "Ratios and ROAS cover web campaigns only: app campaigns report installs, not purchases. "
        "Organic channels have no spend, so CAC and ROAS are blank."
    )

# ---------- Trend ----------
with tab_trend:
    weekly = q.weekly_reconciliation(con, start, end, channels)
    spend = q.weekly_spend(con, start, end, channels)
    left, right = st.columns(2)
    with left:
        st.subheader("Weekly over-reporting ratio")
        fig = go.Figure()
        for ch, g in weekly.groupby("channel"):
            fig.add_scatter(x=g.week, y=g.over_reporting_ratio, mode="lines+markers",
                            name=CHANNEL_LABELS.get(ch, ch), line=dict(color=CHANNEL_COLORS[ch], width=2.5))
        fig.add_hline(y=1, line_dash="dot", line_color="#5b6175",
                      annotation_text="1.0 = claims match Stripe", annotation_position="bottom right")
        st.plotly_chart(layout(fig, yaxis_title="Claimed ÷ verified"), width="stretch")
    with right:
        st.subheader("Weekly spend by channel")
        fig = go.Figure()
        for ch, g in spend.groupby("channel"):
            fig.add_bar(x=g.week, y=g.spend_aed, name=CHANNEL_LABELS.get(ch, ch),
                        marker_color=CHANNEL_COLORS[ch])
        st.plotly_chart(layout(fig, barmode="stack", yaxis_title="AED"), width="stretch")
    st.subheader("Weekly verified ROAS")
    fig = go.Figure()
    for ch, g in weekly.groupby("channel"):
        fig.add_scatter(x=g.week, y=g.verified_roas, mode="lines+markers", name=CHANNEL_LABELS.get(ch, ch),
                        line=dict(color=CHANNEL_COLORS[ch], width=2.5))
    st.plotly_chart(layout(fig, height=320, yaxis_title="Verified ROAS (web)"), width="stretch")
    st.caption(
        "Weeks start on Monday. Only complete weeks inside the date filter are shown. Meta's "
        "weekly ratio swings more because it rests on about 27 verified web orders a week."
    )

# ---------- Campaigns ----------
with tab_camp:
    camp = q.campaigns(con, start, end, channels)
    st.subheader("Campaigns")
    st.dataframe(
        camp.assign(channel=camp.channel.map(name_of))[
            ["channel", "campaign_name", "objective", "spend_aed", "clicks", "claimed_purchases",
             "verified_orders", "platform_roas", "verified_roas", "verified_revenue_aed"]
        ],
        hide_index=True,
        width="stretch",
        column_config={
            "channel": "Channel",
            "campaign_name": "Campaign",
            "objective": "Objective",
            "spend_aed": st.column_config.NumberColumn("Spend (AED)", format="%,.0f"),
            "clicks": st.column_config.NumberColumn("Clicks", format="%,.0f"),
            "claimed_purchases": st.column_config.NumberColumn("Claimed purchases", format="%,.0f"),
            "verified_orders": st.column_config.NumberColumn("Verified orders", format="%,.0f"),
            "platform_roas": st.column_config.NumberColumn("Platform ROAS", format="%.2f"),
            "verified_roas": st.column_config.NumberColumn("Verified ROAS", format="%.2f"),
            "verified_revenue_aed": st.column_config.NumberColumn("Verified revenue (AED)", format="%,.0f"),
        },
    )
    st.caption(
        "Campaign names are the current name from the SCD2 snapshot. Verified orders on app "
        "campaigns are app orders from installs AppsFlyer credits to the campaign."
    )

# ---------- Attribution audit ----------
with tab_audit:
    mm = q.match_methods(con, start, end, channels)
    st.subheader("What decided each order's channel")
    st.markdown(
        "Every order carries a `match_method`, so any channel's credit can be traced back to "
        "the evidence: a click id, a UTM, a GA4 session or an AppsFlyer install."
    )
    pivot = mm.pivot_table(index="channel", columns="match_method", values="orders", fill_value=0)
    pivot = pivot.loc[pivot.sum(axis=1).sort_values().index]
    pivot.index = [name_of.get(c, c) for c in pivot.index]
    fig = go.Figure()
    method_colors = {
        "gclid": "#3a3fd8", "fbclid": "#b56d10", "appsflyer_id": "#2a9d8f",
        "ga_client_id": "#8b8fe8", "utm": "#a3a8b8", "unmatched": "#d64545",
    }
    for col in [m for m in method_colors if m in pivot.columns]:
        fig.add_bar(y=pivot.index, x=pivot[col], name=col, orientation="h",
                    marker_color=method_colors[col])
    st.plotly_chart(layout(fig, height=420, barmode="stack", xaxis_title="Orders"), width="stretch")

st.divider()
st.caption(
    "Source: marts.fct_channel_reconciliation, fct_orders, fct_ad_spend_daily, "
    "fct_platform_reported_conversions, dim_channel, dim_campaign. Attribution rule: last "
    "non-direct GA4 session within 30 days, checkout click ids and UTMs as fallback."
)

con.close()
