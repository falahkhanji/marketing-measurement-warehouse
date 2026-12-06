-- SYNTHETIC Apple Search Ads campaign report exports, renamed to Fivetran ad_reporting column names.
-- One row per day and ad group. Dates are UTC; spend is USD.
with source as (
    select * from {{ source('apple_search_ads', 'campaign_report') }}
)

select
    'apple_search_ads' as platform,
    date as date_day,
    'UTC' as account_timezone,
    campaign_id,
    campaign_name,
    ad_group_id,
    ad_group_name,
    upper(currency) as currency_code,
    impressions,
    taps as clicks,
    spend,
    installs,
    _file,
    _line,
    _loaded_at
from source
