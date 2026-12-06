-- SYNTHETIC Google Ads "Ad report" exports, renamed to Fivetran ad_reporting column names
-- so the native Google Ads connector can replace the CSVs later with only a source change.
-- date_day is the account's date (Asia/Dubai); spend is in the account currency (AED).
with source as (
    select * from {{ source('google_ads', 'ad_report') }}
)

select
    'google_ads' as platform,
    day as date_day,
    'Asia/Dubai' as account_timezone,
    campaign_id,
    campaign as campaign_name,
    campaign_type,
    ad_group_id,
    ad_group as ad_group_name,
    ad_id,
    upper(currency_code) as currency_code,
    impr as impressions,
    clicks,
    cost as spend,
    conversions,
    conv_value as conversions_value,
    _file,
    _line,
    _loaded_at
from source
