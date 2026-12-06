-- One row per date and channel: what the ad platforms claim against Stripe-verified orders and
-- revenue. This replaces the Monday spreadsheet. SYNTHETIC data: the gaps are properties of the
-- simulation, not business findings.
--
-- Dates: spend and platform claims are on each ad account's own date (Meta reports on Los Angeles
-- dates and dates claims by click day); verified orders and installs are on the Dubai date. Daily
-- rows therefore don't line up exactly; compare totals over a week or longer.
-- Web purchases are compared with verified web orders. App campaigns report installs, which are
-- compared with AppsFlyer-attributed installs. Ratios are left to queries and metrics, because
-- a ratio of daily rows is not the ratio of the totals.
with spend as (
    select
        date_day,
        platform as channel,
        sum(spend_aed) as spend_aed,
        sum(spend_usd) as spend_usd,
        sum(case when campaign_objective = 'web' then spend_aed else 0 end) as web_spend_aed
    from {{ ref('fct_ad_spend_daily') }}
    group by 1, 2
),

claims as (
    select
        date_day,
        platform as channel,
        sum(platform_reported_purchases) as platform_reported_web_purchases,
        sum(platform_reported_purchase_value_aed) as platform_reported_web_revenue_aed,
        sum(platform_reported_installs) as platform_reported_installs
    from {{ ref('fct_platform_reported_conversions') }}
    group by 1, 2
),

verified as (
    select
        order_date as date_day,
        channel,
        count(*) as verified_orders,
        sum(case when order_surface = 'web' then 1 else 0 end) as verified_web_orders,
        sum(case when order_surface = 'app' then 1 else 0 end) as verified_app_orders,
        sum(gross_amount_aed) as verified_gross_revenue_aed,
        sum(net_amount_aed) as verified_net_revenue_aed,
        sum(case when order_surface = 'web' then net_amount_aed else 0 end) as verified_web_net_revenue_aed,
        sum(case when is_first_order then 1 else 0 end) as verified_new_customers
    from {{ ref('fct_orders') }}
    group by 1, 2
),

installs as (
    select
        {{ to_business_date('installed_at') }} as date_day,
        {{ channel_from_appsflyer('media_source') }} as channel,
        count(*) as appsflyer_attributed_installs
    from {{ ref('stg_appsflyer__installs') }}
    group by 1, 2
),

keys as (
    select
        date_day,
        channel
    from spend
    union
    select
        date_day,
        channel
    from claims
    union
    select
        date_day,
        channel
    from verified
    union
    select
        date_day,
        channel
    from installs
)

select
    cast(keys.date_day as date) as date_day,
    cast(keys.channel as varchar) as channel,
    cast(coalesce(spend.spend_aed, 0) as decimal(18, 2)) as spend_aed,
    cast(coalesce(spend.spend_usd, 0) as decimal(18, 2)) as spend_usd,
    cast(coalesce(spend.web_spend_aed, 0) as decimal(18, 2)) as web_spend_aed,
    cast(coalesce(claims.platform_reported_web_purchases, 0) as decimal(18, 2)) as platform_reported_web_purchases,
    cast(coalesce(claims.platform_reported_web_revenue_aed, 0) as decimal(18, 2)) as platform_reported_web_revenue_aed,
    cast(coalesce(verified.verified_web_orders, 0) as bigint) as verified_web_orders,
    cast(coalesce(verified.verified_web_net_revenue_aed, 0) as decimal(18, 2)) as verified_web_net_revenue_aed,
    cast(coalesce(claims.platform_reported_web_purchases, 0) - coalesce(verified.verified_web_orders, 0) as decimal(18, 2))
        as web_purchase_gap,
    cast(
        coalesce(claims.platform_reported_web_revenue_aed, 0)
        - coalesce(verified.verified_web_net_revenue_aed, 0) as decimal(18, 2)
    ) as web_revenue_gap_aed,
    cast(coalesce(verified.verified_orders, 0) as bigint) as verified_orders,
    cast(coalesce(verified.verified_app_orders, 0) as bigint) as verified_app_orders,
    cast(coalesce(verified.verified_gross_revenue_aed, 0) as decimal(18, 2)) as verified_gross_revenue_aed,
    cast(coalesce(verified.verified_net_revenue_aed, 0) as decimal(18, 2)) as verified_net_revenue_aed,
    cast(coalesce(verified.verified_new_customers, 0) as bigint) as verified_new_customers,
    cast(coalesce(claims.platform_reported_installs, 0) as decimal(18, 2)) as platform_reported_installs,
    cast(coalesce(installs.appsflyer_attributed_installs, 0) as bigint) as appsflyer_attributed_installs
from keys
left join spend on spend.date_day = keys.date_day and spend.channel = keys.channel
left join claims on claims.date_day = keys.date_day and claims.channel = keys.channel
left join verified on verified.date_day = keys.date_day and verified.channel = keys.channel
left join installs on installs.date_day = keys.date_day and installs.channel = keys.channel
