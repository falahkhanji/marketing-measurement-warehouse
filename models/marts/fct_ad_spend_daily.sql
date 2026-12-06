-- One row per account date, platform and campaign. Spend in the account currency and in AED and
-- USD. date_day is the ad account's own date (see account_timezone). SYNTHETIC data.
select
    cast(date_day as date) as date_day,
    cast(platform as varchar) as platform,
    cast(campaign_id as varchar) as campaign_id,
    cast(max(campaign_name) as varchar) as campaign_name,
    cast(max(campaign_objective) as varchar) as campaign_objective,
    cast(max(account_timezone) as varchar) as account_timezone,
    cast(max(currency_code) as varchar) as currency_code,
    cast(sum(spend) as decimal(18, 2)) as spend,
    cast(sum(spend_aed) as decimal(18, 2)) as spend_aed,
    cast(sum(spend_usd) as decimal(18, 2)) as spend_usd,
    cast(sum(impressions) as bigint) as impressions,
    cast(sum(clicks) as bigint) as clicks
from {{ ref('int_ad_spend__unioned') }}
group by 1, 2, 3
