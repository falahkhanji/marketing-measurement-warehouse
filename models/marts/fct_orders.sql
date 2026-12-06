-- One row per Stripe payment (one per storefront order). Revenue is Stripe's, net of refunds,
-- in the charge currency and in AED and USD. Channel and campaign come from
-- int_orders__with_click_ids. SYNTHETIC data: results are properties of the simulation.
with payments as (
    select * from {{ ref('int_payments__net_of_refunds') }}
),

orders as (
    select * from {{ ref('int_orders__with_click_ids') }}
),

shop_orders as (
    select
        order_id,
        country_code
    from {{ ref('stg_shop__orders') }}
)

select
    cast(orders.order_id as varchar) as order_id,
    cast(payments.charge_id as varchar) as charge_id,
    cast(payments.payment_intent_id as varchar) as payment_intent_id,
    cast(orders.customer_id as bigint) as customer_id,
    cast(orders.ordered_at as timestamp) as ordered_at,
    cast(orders.order_date as date) as order_date,
    cast(orders.order_platform as varchar) as order_platform,
    cast(case when orders.order_platform = 'web' then 'web' else 'app' end as varchar) as order_surface,
    cast(shop_orders.country_code as varchar) as country_code,
    cast(row_number() over (partition by orders.customer_id order by orders.ordered_at, orders.order_id) = 1 as boolean)
        as is_first_order,
    cast(orders.channel as varchar) as channel,
    cast(orders.campaign_id as varchar) as campaign_id,
    cast(orders.match_method as varchar) as match_method,
    cast(orders.unmatched_reason as varchar) as unmatched_reason,
    cast(orders.matched_session_key as varchar) as matched_session_key,
    cast(payments.currency as varchar) as currency,
    cast(payments.gross_amount as decimal(18, 2)) as gross_amount,
    cast(payments.refunded_amount as decimal(18, 2)) as refunded_amount,
    cast(payments.net_amount as decimal(18, 2)) as net_amount,
    cast(payments.gross_amount_aed as decimal(18, 2)) as gross_amount_aed,
    cast(payments.net_amount_aed as decimal(18, 2)) as net_amount_aed,
    cast(payments.gross_amount_usd as decimal(18, 2)) as gross_amount_usd,
    cast(payments.net_amount_usd as decimal(18, 2)) as net_amount_usd,
    cast(payments.refund_count as bigint) as refund_count,
    cast(payments.has_dispute as boolean) as has_dispute,
    cast(payments.dispute_status as varchar) as dispute_status
from orders
inner join payments on payments.order_id = orders.order_id
inner join shop_orders on shop_orders.order_id = orders.order_id
