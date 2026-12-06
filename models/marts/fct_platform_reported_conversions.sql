-- One row per account date, platform and campaign: what each ad platform CLAIMS. Purchases for
-- web campaigns, installs for app campaigns. These are platform numbers, not verified outcomes.
-- SYNTHETIC data.
select
    cast(date_day as date) as date_day,
    cast(platform as varchar) as platform,
    cast(campaign_id as varchar) as campaign_id,
    cast(max(campaign_objective) as varchar) as campaign_objective,
    cast(max(currency_code) as varchar) as currency_code,
    cast(sum(platform_reported_purchases) as decimal(18, 2)) as platform_reported_purchases,
    cast(sum(platform_reported_purchase_value) as decimal(18, 2)) as platform_reported_purchase_value,
    cast(sum(platform_reported_purchase_value_aed) as decimal(18, 2)) as platform_reported_purchase_value_aed,
    cast(sum(platform_reported_installs) as decimal(18, 2)) as platform_reported_installs
from {{ ref('int_ad_spend__unioned') }}
group by 1, 2, 3
