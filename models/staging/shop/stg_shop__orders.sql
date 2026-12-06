-- SYNTHETIC data: Wadi & Weft is a fictional retailer.
-- Amounts ending _aed are in dirhams. total_presentment is what the customer was charged, in presentment_currency.
with source as (
    select * from {{ source('shop', 'orders') }}
)

select
    order_id,
    order_number,
    customer_id,
    {{ to_utc('created_at') }} as ordered_at,
    source_platform as order_platform,
    upper(country_code) as country_code,
    upper(currency) as presentment_currency,
    subtotal_aed,
    discount_aed,
    shipping_aed,
    tax_aed,
    total_aed,
    total_presentment,
    financial_status,
    landing_utm_source,
    landing_utm_medium,
    landing_utm_campaign,
    _file,
    _line,
    _loaded_at
from source
