-- SYNTHETIC events in the GA4 BigQuery export shape (one JSON document per event).
-- event_date is the property's date (Asia/Dubai); event_at is UTC.
-- fbclid only appears in the page_location query string, as in the real export.
with source as (
    select * from {{ source('ga4', 'events') }}
),

parsed as (
    select
        {{ json_text('event', 'event_name') }} as event_name,
        {{ json_text('event', 'event_date') }} as event_date_text,
        cast({{ json_text('event', 'event_timestamp') }} as bigint) as event_timestamp_micros,
        {{ json_text('event', 'user_pseudo_id') }} as user_pseudo_id,
        {{ json_text('event', 'user_id') }} as user_id,
        cast({{ ga4_param('event', 'ga_session_id', 'int_value') }} as bigint) as ga_session_id,
        cast({{ ga4_param('event', 'ga_session_number', 'int_value') }} as bigint) as ga_session_number,
        cast({{ ga4_param('event', 'engaged_session_event', 'int_value') }} as bigint) as engaged_session_event,
        {{ ga4_param('event', 'page_location', 'string_value') }} as page_location,
        {{ ga4_param('event', 'page_referrer', 'string_value') }} as page_referrer,
        {{ ga4_param('event', 'currency', 'string_value') }} as event_currency,
        {{ json_text('event', 'ecommerce.transaction_id') }} as transaction_id,
        cast({{ json_text('event', 'ecommerce.purchase_revenue') }} as decimal(14, 2)) as purchase_revenue,
        cast({{ json_text('event', 'ecommerce.purchase_revenue_in_usd') }} as decimal(14, 2)) as purchase_revenue_in_usd,
        cast({{ json_text('event', 'ecommerce.total_item_quantity') }} as bigint) as total_item_quantity,
        {{ json_text('event', 'traffic_source.source') }} as user_first_source,
        {{ json_text('event', 'traffic_source.medium') }} as user_first_medium,
        {{ json_text('event', 'traffic_source.name') }} as user_first_campaign,
        {{ json_text('event', 'collected_traffic_source.manual_source') }} as utm_source,
        {{ json_text('event', 'collected_traffic_source.manual_medium') }} as utm_medium,
        {{ json_text('event', 'collected_traffic_source.manual_campaign_name') }} as utm_campaign,
        {{ json_text('event', 'collected_traffic_source.manual_content') }} as utm_content,
        {{ json_text('event', 'collected_traffic_source.gclid') }} as gclid,
        {{ json_text('event', 'platform') }} as stream_platform,
        {{ json_text('event', 'stream_id') }} as stream_id,
        {{ json_text('event', 'device.category') }} as device_category,
        {{ json_text('event', 'device.operating_system') }} as device_operating_system,
        {{ json_text('event', 'geo.country') }} as geo_country,
        {{ json_text('event', 'geo.city') }} as geo_city,
        _file,
        _line,
        _loaded_at
    from source
)

select
    {{ dbt_utils.generate_surrogate_key(['user_pseudo_id', 'ga_session_id', 'event_timestamp_micros', 'event_name']) }}
        as event_id,
    {{ parse_yyyymmdd('event_date_text') }} as event_date,
    {{ epoch_to_utc('event_timestamp_micros', unit='microseconds') }} as event_at,
    event_name,
    user_pseudo_id,
    user_id,
    ga_session_id,
    {{ dbt_utils.generate_surrogate_key(['user_pseudo_id', 'ga_session_id']) }} as session_key,
    ga_session_number,
    engaged_session_event = 1 as is_engaged_session_event,
    page_location,
    page_referrer,
    {{ regexp_group('lower(page_referrer)', '^https?://([^/:?#]+)') }} as page_referrer_host,
    event_currency,
    transaction_id,
    purchase_revenue,
    purchase_revenue_in_usd,
    total_item_quantity,
    user_first_source,
    user_first_medium,
    user_first_campaign,
    utm_source,
    utm_medium,
    utm_campaign,
    utm_content,
    gclid,
    {{ regexp_group('page_location', '[?&]fbclid=([^&#]+)') }} as fbclid,
    stream_platform,
    stream_id,
    device_category,
    device_operating_system,
    geo_country,
    geo_city,
    _file,
    _line,
    _loaded_at
from parsed
