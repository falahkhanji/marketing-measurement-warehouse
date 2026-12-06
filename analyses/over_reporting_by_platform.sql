-- How much more do the ad platforms claim than Stripe verifies? Whole window, web purchases.
-- SYNTHETIC data: the answer is a property of the simulation.
select
    channel,
    sum(platform_reported_web_purchases) as claimed_purchases,
    sum(verified_web_orders) as verified_orders,
    round(sum(platform_reported_web_purchases) / nullif(sum(verified_web_orders), 0), 3) as over_reporting_ratio,
    sum(platform_reported_web_revenue_aed) as claimed_revenue_aed,
    sum(verified_web_net_revenue_aed) as verified_net_revenue_aed
from {{ ref('fct_channel_reconciliation') }}
where channel in ('google_ads', 'meta_ads')
group by rollup (channel)
order by channel nulls last
