-- SYNTHETIC AppsFlyer raw-data report. Times are already UTC.
-- 55% of iOS paid installs were simulated as unattributable (ATT), so they show as organic here.
with source as (
    select * from {{ source('appsflyer', 'installs') }}
)

select
    appsflyer_id,
    install_time as installed_at,
    attributed_touch_type,
    attributed_touch_time as attributed_touch_at,
    media_source,
    channel,
    campaign as campaign_name,
    campaign_id,
    adset as ad_group_name,
    adset_id as ad_group_id,
    ad_id,
    platform as app_platform,
    upper(country_code) as country_code,
    app_id,
    is_retargeting,
    cast(customer_user_id as bigint) as customer_id,
    _file,
    _line,
    _loaded_at
from source
