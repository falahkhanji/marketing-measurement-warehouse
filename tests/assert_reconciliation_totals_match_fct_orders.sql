-- fct_channel_reconciliation must account for every Stripe-verified order and dirham in fct_orders.
with recon as (
    select
        sum(verified_orders) as orders,
        sum(verified_net_revenue_aed) as net_aed,
        sum(verified_gross_revenue_aed) as gross_aed
    from {{ ref('fct_channel_reconciliation') }}
),

orders as (
    select
        count(*) as orders,
        sum(net_amount_aed) as net_aed,
        sum(gross_amount_aed) as gross_aed
    from {{ ref('fct_orders') }}
)

select
    recon.*,
    orders.orders as fct_orders,
    orders.net_aed as fct_net_aed,
    orders.gross_aed as fct_gross_aed
from recon cross join orders
where recon.orders <> orders.orders
    or abs(recon.net_aed - orders.net_aed) > 0.01
    or abs(recon.gross_aed - orders.gross_aed) > 0.01
