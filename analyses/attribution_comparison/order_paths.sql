-- Every GA4 session in the 30 days before each web order, one row per order and touch.
-- SYNTHETIC data: path shapes are properties of the simulation.
-- Same window, client id and tie-break as int_orders__with_click_ids, so the last non-direct touch
-- here must reproduce the warehouse's channel. An order with no session in the window keeps one row
-- with a null session_key; compare_models.py gives it the warehouse's channel (checkout fallback).
-- last_rank is the touch's position counted back from the order (1 = last).
with orders as (
    select
        order_id,
        ordered_at,
        ga_client_id,
        channel as warehouse_channel,
        campaign_id as warehouse_campaign_id
    from {{ ref('int_orders__with_click_ids') }}
    where order_platform = 'web'
),

revenue as (
    select
        order_id,
        net_amount_aed
    from {{ ref('fct_orders') }}
),

sessions as (
    select
        session_key,
        user_pseudo_id,
        session_start_at,
        session_channel,
        utm_campaign
    from {{ ref('int_sessions') }}
)

select
    orders.order_id,
    orders.ordered_at,
    orders.ga_client_id,
    orders.warehouse_channel,
    orders.warehouse_campaign_id,
    revenue.net_amount_aed,
    sessions.session_key,
    sessions.session_start_at,
    sessions.session_channel,
    sessions.utm_campaign,
    row_number() over (
        partition by orders.order_id
        order by sessions.session_start_at desc, sessions.session_key asc
    ) as last_rank
from orders
inner join revenue on revenue.order_id = orders.order_id
left join sessions
    on sessions.user_pseudo_id = orders.ga_client_id
        and sessions.session_start_at <= orders.ordered_at
        and sessions.session_start_at > {{ dbt.dateadd('day', -1 * var('attribution_window_days'), 'orders.ordered_at') }}
order by orders.order_id asc, last_rank desc
