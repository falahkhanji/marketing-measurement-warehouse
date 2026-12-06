-- SYNTHETIC data in Stripe's API shape. Amounts converted from minor units; currency upper-cased.
with source as (
    select * from {{ source('stripe', 'payment_intents') }}
)

select
    id as payment_intent_id,
    {{ epoch_to_utc('created') }} as created_at,
    {{ minor_to_major('amount') }} as amount,
    upper(currency) as currency,
    customer as stripe_customer_id,
    status as payment_intent_status,
    {{ json_text('metadata', 'order_id') }} as order_id,
    {{ json_text('metadata', 'platform') }} as order_platform,
    {{ json_text('metadata', 'utm_source') }} as utm_source,
    {{ json_text('metadata', 'utm_medium') }} as utm_medium,
    {{ json_text('metadata', 'utm_campaign') }} as utm_campaign,
    {{ json_text('metadata', 'utm_content') }} as utm_content,
    {{ json_text('metadata', 'gclid') }} as gclid,
    {{ json_text('metadata', 'fbclid') }} as fbclid,
    {{ json_text('metadata', 'ga_client_id') }} as ga_client_id,
    {{ json_text('metadata', 'appsflyer_id') }} as appsflyer_id,
    _file,
    _line,
    _loaded_at
from source
