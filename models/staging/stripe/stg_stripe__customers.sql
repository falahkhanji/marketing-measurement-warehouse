-- SYNTHETIC data in Stripe's API shape. The raw email (example.invalid) is dropped here;
-- the storefront keeps a hash, and the shop customer id comes from metadata.
with source as (
    select * from {{ source('stripe', 'customers') }}
)

select
    id as stripe_customer_id,
    {{ epoch_to_utc('created') }} as created_at,
    upper(address_country) as country_code,
    cast({{ json_text('metadata', 'shop_customer_id') }} as bigint) as customer_id,
    _file,
    _line,
    _loaded_at
from source
