-- Q4. How did each order get tied to a channel, and why could some not be tied at all?
-- SYNTHETIC data: the answer is a property of the simulation.
-- match_method is the strongest id that supports the order's channel. unmatched_reason is set
-- only when match_method is unmatched. A web order that reaches 'direct' through GA4 is matched.
select
    order_platform,
    match_method,
    coalesce(unmatched_reason, '-') as unmatched_reason,
    count(*) as orders,
    round(100.0 * count(*) / sum(count(*)) over (partition by order_platform), 1) as pct_of_platform_orders,
    sum(net_amount_aed) as net_revenue_aed
from {{ ref('fct_orders') }}
group by order_platform, match_method, coalesce(unmatched_reason, '-')
order by order_platform asc, orders desc
