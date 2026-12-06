-- Q10. Meta's ad account reports on Los Angeles dates, and the business reports on Dubai dates,
-- 11 to 12 hours ahead. How much does that shift move Meta's verified orders between days, and
-- how much closer do Meta's daily claims sit to verified orders counted on Meta's own clock?
-- SYNTHETIC data: the answer is a property of the simulation.
-- Meta claims more orders than it drove, so the mean daily gap stays above zero on either clock.
-- The point is the difference between the two. Days at the edges of the window, where only one
-- clock has orders, are left out.
with meta_orders as (
    select
        order_date as dubai_date,
        {{ to_business_date('ordered_at', 'America/Los_Angeles') }} as los_angeles_date
    from {{ ref('fct_orders') }}
    where channel = 'meta_ads'
        and order_platform = 'web'
),

by_dubai_date as (
    select
        dubai_date as date_day,
        count(*) as verified_orders
    from meta_orders
    group by 1
),

by_los_angeles_date as (
    select
        los_angeles_date as date_day,
        count(*) as verified_orders
    from meta_orders
    group by 1
),

claimed as (
    select
        date_day,
        sum(platform_reported_purchases) as claimed_purchases
    from {{ ref('fct_platform_reported_conversions') }}
    where platform = 'meta_ads'
    group by 1
),

daily as (
    select
        claimed.date_day,
        claimed.claimed_purchases,
        coalesce(by_dubai_date.verified_orders, 0) as verified_on_dubai_date,
        coalesce(by_los_angeles_date.verified_orders, 0) as verified_on_los_angeles_date
    from claimed
    left join by_dubai_date on by_dubai_date.date_day = claimed.date_day
    left join by_los_angeles_date on by_los_angeles_date.date_day = claimed.date_day
    where claimed.date_day >= (select min(meta_orders.dubai_date) from meta_orders)
        and claimed.date_day <= (select max(meta_orders.los_angeles_date) from meta_orders)
)

select
    (select count(*) from meta_orders) as meta_web_orders,
    (
        select sum(case when meta_orders.dubai_date <> meta_orders.los_angeles_date then 1 else 0 end)
        from meta_orders
    ) as orders_on_a_different_date,
    count(*) as days_compared,
    round(avg(abs(claimed_purchases - verified_on_dubai_date)), 2) as mean_daily_gap_dubai_dates,
    round(avg(abs(claimed_purchases - verified_on_los_angeles_date)), 2) as mean_daily_gap_los_angeles_dates,
    round(corr(claimed_purchases, verified_on_dubai_date), 3) as correlation_dubai_dates,
    round(corr(claimed_purchases, verified_on_los_angeles_date), 3) as correlation_los_angeles_dates
from daily
