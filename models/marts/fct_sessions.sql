{{ config(
    materialized='incremental',
    unique_key='session_key',
    incremental_strategy='delete+insert',
    on_schema_change='fail'
) }}
-- One row per GA4 session. Incremental: each run reprocesses the last few session dates
-- (var sessions_lookback_days) so late events land in the right session. SYNTHETIC data.
with sessions as (
    select * from {{ ref('int_sessions') }}
    {% if is_incremental() %}
        where session_date >= (
                select {{ dbt.dateadd('day', -1 * var('sessions_lookback_days'), 'max(session_date)') }} from {{ this }}
            )
    {% endif %}
)

select
    cast(session_key as varchar) as session_key,
    cast(user_pseudo_id as varchar) as user_pseudo_id,
    cast(ga_session_id as bigint) as ga_session_id,
    cast(ga_session_number as bigint) as ga_session_number,
    cast(session_date as date) as session_date,
    cast(session_start_at as timestamp) as session_start_at,
    cast(session_end_at as timestamp) as session_end_at,
    cast(session_channel as varchar) as session_channel,
    cast(is_tagged as boolean) as is_tagged,
    cast(utm_source as varchar) as utm_source,
    cast(utm_medium as varchar) as utm_medium,
    cast(utm_campaign as varchar) as utm_campaign,
    cast(gclid as varchar) as gclid,
    cast(fbclid as varchar) as fbclid,
    cast(landing_page_location as varchar) as landing_page_location,
    cast(device_category as varchar) as device_category,
    cast(geo_country as varchar) as geo_country,
    cast(event_count as bigint) as event_count,
    cast(page_views as bigint) as page_views,
    cast(add_to_carts as bigint) as add_to_carts,
    cast(purchase_events as bigint) as purchase_events,
    cast(transaction_id as varchar) as transaction_id
from sessions
