-- SYNTHETIC data in Stripe's API shape.
with source as (
    select * from {{ source('stripe', 'refunds') }}
)

select
    id as refund_id,
    charge as charge_id,
    payment_intent as payment_intent_id,
    {{ epoch_to_utc('created') }} as refunded_at,
    {{ minor_to_major('amount') }} as amount,
    upper(currency) as currency,
    status as refund_status,
    reason as refund_reason,
    _file,
    _line,
    _loaded_at
from source
