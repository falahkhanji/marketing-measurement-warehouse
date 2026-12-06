-- SYNTHETIC Google Ads click_view report: one row per click with a gclid.
-- click_date is the account date (Asia/Dubai); clicked_at is UTC.
with source as (
    select * from {{ source('google_ads', 'click_view') }}
)

select
    gclid,
    click_date,
    {{ to_utc('click_timestamp_account_tz') }} as clicked_at,
    campaign_id,
    ad_group_id,
    ad_id,
    lower(device) as device,
    _file,
    _line,
    _loaded_at
from source
