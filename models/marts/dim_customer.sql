-- One row per storefront customer: first order, order count, and the acquisition channel
-- (channel of the first order; for app registrants with no order, the install's channel).
-- SYNTHETIC data.
with customers as (
    select * from {{ ref('stg_shop__customers') }}
),

orders as (
    select * from {{ ref('fct_orders') }}
),

first_orders as (
    select
        customer_id,
        min(ordered_at) as first_ordered_at,
        min(order_date) as first_order_date,
        count(*) as order_count,
        sum(net_amount_aed) as lifetime_net_revenue_aed,
        max(case when is_first_order then channel end) as first_order_channel,
        max(case when is_first_order then order_platform end) as first_order_platform
    from orders
    group by 1
),

app_installs as (
    select
        customer_id,
        {{ channel_from_appsflyer('min_by(media_source, installed_at)') }} as install_channel
    from {{ ref('stg_appsflyer__installs') }}
    where customer_id is not null
    group by 1
)

select
    cast(customers.customer_id as bigint) as customer_id,
    cast(customers.created_at as timestamp) as created_at,
    cast(customers.country_code as varchar) as country_code,
    cast(customers.signup_platform as varchar) as signup_platform,
    cast(customers.accepts_marketing as boolean) as accepts_marketing,
    cast(first_orders.first_ordered_at as timestamp) as first_ordered_at,
    cast(first_orders.first_order_date as date) as first_order_date,
    cast(first_orders.first_order_platform as varchar) as first_order_platform,
    cast(coalesce(first_orders.order_count, 0) as bigint) as order_count,
    cast(coalesce(first_orders.lifetime_net_revenue_aed, 0) as decimal(18, 2)) as lifetime_net_revenue_aed,
    cast(first_orders.customer_id is not null as boolean) as is_buyer,
    cast(coalesce(first_orders.first_order_channel, app_installs.install_channel, 'unattributed') as varchar)
        as acquisition_channel
from customers
left join first_orders on first_orders.customer_id = customers.customer_id
left join app_installs on app_installs.customer_id = customers.customer_id
