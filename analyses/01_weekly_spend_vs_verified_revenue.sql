-- Q1. Each week, what did we spend per paid channel, and how much Stripe-verified net revenue
-- came back through that channel? Weeks start on Monday (dim_date.week_start_date).
-- SYNTHETIC data: the answer is a property of the simulation.
-- Spend sits on each ad account's own date (Dubai, Los Angeles or UTC); revenue sits on the
-- Dubai order date. Weekly totals smooth out that one-day offset.
with daily as (
    select
        reconciliation.channel,
        dates.week_start_date,
        reconciliation.spend_aed,
        reconciliation.verified_net_revenue_aed,
        reconciliation.verified_orders
    from {{ ref('fct_channel_reconciliation') }} as reconciliation
    inner join {{ ref('dim_date') }} as dates
        on dates.date_day = reconciliation.date_day
    inner join {{ ref('dim_channel') }} as channels
        on channels.channel = reconciliation.channel
    where channels.is_paid
)

select
    week_start_date,
    channel,
    sum(spend_aed) as spend_aed,
    sum(verified_orders) as verified_orders,
    sum(verified_net_revenue_aed) as verified_net_revenue_aed,
    round(sum(verified_net_revenue_aed) / nullif(sum(spend_aed), 0), 2) as verified_roas
from daily
group by week_start_date, channel
order by week_start_date, channel
