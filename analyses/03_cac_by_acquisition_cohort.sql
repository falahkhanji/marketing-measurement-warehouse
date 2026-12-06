-- Q3. What did a new customer cost, by the month of their first order and the channel that
-- brought them, and how much net revenue has each cohort returned so far?
-- SYNTHETIC data: the answer is a property of the simulation.
-- CAC = the channel's spend in the month (web and app campaigns) / customers whose first order
-- fell in that month and was attributed to the channel. Later cohorts have had less time to
-- reorder, so revenue per customer is not comparable across months.
with cohorts as (
    select
        acquisition_channel as channel,
        {{ dbt.date_trunc('month', 'first_order_date') }} as cohort_month,
        count(*) as new_customers,
        sum(lifetime_net_revenue_aed) as cohort_net_revenue_aed
    from {{ ref('dim_customer') }}
    where is_buyer
    group by acquisition_channel, {{ dbt.date_trunc('month', 'first_order_date') }}
),

spend as (
    select
        channel,
        {{ dbt.date_trunc('month', 'date_day') }} as spend_month,
        sum(spend_aed) as spend_aed
    from {{ ref('fct_channel_reconciliation') }}
    group by channel, {{ dbt.date_trunc('month', 'date_day') }}
)

select
    cast(cohorts.cohort_month as date) as cohort_month,
    cohorts.channel,
    cohorts.new_customers,
    spend.spend_aed,
    round(spend.spend_aed / nullif(cohorts.new_customers, 0), 0) as cac_aed,
    cohorts.cohort_net_revenue_aed,
    round(cohorts.cohort_net_revenue_aed / nullif(cohorts.new_customers, 0), 0) as net_revenue_per_customer_aed
from cohorts
inner join {{ ref('dim_channel') }} as channels
    on channels.channel = cohorts.channel
left join spend
    on spend.channel = cohorts.channel
        and spend.spend_month = cohorts.cohort_month
where channels.is_paid
order by cohort_month, cohorts.channel
