-- SYNTHETIC Meta Ads Manager weekly exports, renamed to Fivetran ad_reporting column names.
-- date_day is the account's date (America/Los_Angeles, left on Meta's default); spend is USD.
-- The week of 12 Oct 2026 was uploaded twice ("... (1).csv"). Keep one row per day and ad,
-- preferring the file without the copy suffix (shortest name), then the earliest load.
with source as (
    select * from {{ source('meta_ads', 'ads_export') }}
),

deduplicated as (
    select *
    from source
    qualify row_number() over (
            partition by day, ad_id
            order by length(_file), _file, _loaded_at
        ) = 1
)

select
    'meta_ads' as platform,
    day as date_day,
    'America/Los_Angeles' as account_timezone,
    reporting_starts,
    reporting_ends,
    campaign_id,
    campaign_name,
    ad_set_id as ad_group_id,
    ad_set_name as ad_group_name,
    ad_id,
    ad_name,
    upper(currency) as currency_code,
    impressions,
    link_clicks as clicks,
    amount_spent_usd as spend,
    purchases as conversions,
    purchases_conversion_value as conversions_value,
    app_installs,
    attribution_setting,
    _file,
    _line,
    _loaded_at
from deduplicated
