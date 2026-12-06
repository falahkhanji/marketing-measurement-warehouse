-- Net revenue per order (gross minus refunds) can never go below zero.
select
    order_id,
    net_amount,
    net_amount_aed
from {{ ref('fct_orders') }}
where net_amount < 0 or net_amount_aed < 0
