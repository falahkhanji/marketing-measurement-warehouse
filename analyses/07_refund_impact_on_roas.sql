-- Q7. How much do refunds pull down each paid channel's verified ROAS?
-- SYNTHETIC data: the answer is a property of the simulation.
-- Gross is what Stripe charged; net takes off refunds. Disputes are flagged in fct_orders but not
-- netted off (has_dispute, dispute_status). Refunds land 2 to 21 days after the charge, so the
-- last weeks of the window look better than they will once the late refunds arrive.
with orders as (
    select
        channel,
        count(*) as orders,
        sum(case when refund_count > 0 then 1 else 0 end) as refunded_orders,
        sum(gross_amount_aed) as gross_revenue_aed,
        sum(net_amount_aed) as net_revenue_aed
    from {{ ref('fct_orders') }}
    group by channel
),

spend as (
    select
        channel,
        sum(spend_aed) as spend_aed
    from {{ ref('fct_channel_reconciliation') }}
    group by channel
)

select
    orders.channel,
    orders.orders,
    orders.refunded_orders,
    spend.spend_aed,
    orders.gross_revenue_aed,
    orders.net_revenue_aed,
    round(100.0 * (orders.gross_revenue_aed - orders.net_revenue_aed) / nullif(orders.gross_revenue_aed, 0), 1)
        as pct_revenue_lost,
    round(orders.gross_revenue_aed / nullif(spend.spend_aed, 0), 2) as gross_roas,
    round(orders.net_revenue_aed / nullif(spend.spend_aed, 0), 2) as net_roas
from orders
inner join {{ ref('dim_channel') }} as channels
    on channels.channel = orders.channel
inner join spend
    on spend.channel = orders.channel
where channels.is_paid
order by orders.channel
