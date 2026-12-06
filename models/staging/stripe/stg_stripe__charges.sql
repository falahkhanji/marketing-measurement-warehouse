-- SYNTHETIC data in Stripe's API shape. One row per charge attempt, declines included.
-- Checkout attribution (UTMs, click ids, GA client id) comes from the metadata the storefront writes.
with source as (
    select * from {{ source('stripe', 'charges') }}
)

select
    id as charge_id,
    payment_intent as payment_intent_id,
    {{ epoch_to_utc('created') }} as created_at,
    {{ minor_to_major('amount') }} as amount,
    {{ minor_to_major('amount_refunded') }} as amount_refunded,
    upper(currency) as currency,
    customer as stripe_customer_id,
    status as charge_status,
    paid as is_paid,
    failure_code,
    upper(billing_country) as billing_country,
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
    {{ iso_to_utc(json_text('metadata', 'order_placed_at')) }} as order_placed_at,
    _file,
    _line,
    _loaded_at
from source
