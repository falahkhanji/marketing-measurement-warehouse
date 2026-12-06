-- SYNTHETIC data in Stripe's API shape.
with source as (
    select * from {{ source('stripe', 'disputes') }}
)

select
    id as dispute_id,
    charge as charge_id,
    payment_intent as payment_intent_id,
    {{ epoch_to_utc('created') }} as disputed_at,
    {{ minor_to_major('amount') }} as amount,
    upper(currency) as currency,
    reason as dispute_reason,
    status as dispute_status,
    _file,
    _line,
    _loaded_at
from source
