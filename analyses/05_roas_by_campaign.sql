-- Q5. For each web campaign, what return on ad spend does the platform report, and what does
-- Stripe-verified net revenue say?
-- SYNTHETIC data: the answer is a property of the simulation.
-- Campaigns are keyed on campaign_id, so the renamed Google brand campaign stays one row under
-- its current name. App campaigns are left out: they optimise for installs, not purchases.
with spend as (
    select
        platform,
        campaign_id,
        sum(spend_aed) as spend_aed
    from {{ ref('fct_ad_spend_daily') }}
    where campaign_objective = 'web'
    group by platform, campaign_id
),

claimed as (
    select
        platform,
        campaign_id,
        sum(platform_reported_purchases) as claimed_purchases,
        sum(platform_reported_purchase_value_aed) as claimed_revenue_aed
    from {{ ref('fct_platform_reported_conversions') }}
    where campaign_objective = 'web'
    group by platform, campaign_id
),

verified as (
    select
        channel as platform,
        campaign_id,
        count(*) as verified_orders,
        sum(net_amount_aed) as verified_net_revenue_aed
    from {{ ref('fct_orders') }}
    where order_platform = 'web'
        and campaign_id is not null
    group by channel, campaign_id
)

select
    spend.platform,
    spend.campaign_id,
    campaigns.campaign_name,
    spend.spend_aed,
    claimed.claimed_purchases,
    coalesce(verified.verified_orders, 0) as verified_orders,
    round(claimed.claimed_revenue_aed / nullif(spend.spend_aed, 0), 2) as platform_roas,
    round(coalesce(verified.verified_net_revenue_aed, 0) / nullif(spend.spend_aed, 0), 2) as verified_roas
from spend
left join claimed
    on claimed.platform = spend.platform
        and claimed.campaign_id = spend.campaign_id
left join verified
    on verified.platform = spend.platform
        and verified.campaign_id = spend.campaign_id
left join {{ ref('dim_campaign') }} as campaigns
    on campaigns.platform = spend.platform
        and campaigns.campaign_id = spend.campaign_id
        and campaigns.is_current_name
order by platform_roas - verified_roas desc
