-- Q8. Per channel, how much verified net revenue comes from first orders and how much from
-- customers coming back?
-- SYNTHETIC data: the answer is a property of the simulation.
-- The window is three months, so most customers have had little time to return.
select
    channel,
    sum(case when is_first_order then 1 else 0 end) as first_orders,
    sum(case when not is_first_order then 1 else 0 end) as returning_orders,
    sum(case when is_first_order then net_amount_aed else 0 end) as first_order_net_revenue_aed,
    sum(case when not is_first_order then net_amount_aed else 0 end) as returning_net_revenue_aed,
    round(100.0 * sum(case when not is_first_order then net_amount_aed else 0 end) / nullif(sum(net_amount_aed), 0), 1)
        as pct_revenue_returning
from {{ ref('fct_orders') }}
group by channel
order by sum(net_amount_aed) desc
