-- SYNTHETIC AppsFlyer raw-data report. Times are already UTC.
with source as (
    select * from {{ source('appsflyer', 'in_app_events') }}
)

select
    {{ dbt_utils.generate_surrogate_key(['_file', '_line']) }} as in_app_event_id,
    appsflyer_id,
    event_time as event_at,
    event_name,
    event_revenue,
    upper(event_revenue_currency) as event_revenue_currency,
    {{ json_text('event_value', 'af_order_id') }} as order_id,
    install_time as installed_at,
    media_source,
    campaign as campaign_name,
    campaign_id,
    platform as app_platform,
    upper(country_code) as country_code,
    cast(customer_user_id as bigint) as customer_id,
    _file,
    _line,
    _loaded_at
from source
