-- One row per successful Stripe payment (one per order): gross, refunded and net, in the
-- charge currency and converted to AED and USD at the order date's rate. SYNTHETIC data.
-- Disputes are flagged but not netted off: a dispute can still be won.
with charges as (
    select * from {{ ref('stg_stripe__charges') }}
    where charge_status = 'succeeded'
),

refunds as (
    select
        charge_id,
        count(*) as refund_count,
        sum(amount) as refunded_amount,
        max(refunded_at) as last_refunded_at
    from {{ ref('stg_stripe__refunds') }}
    where refund_status = 'succeeded'
    group by 1
),

disputes as (
    select
        charge_id,
        max(dispute_status) as dispute_status,
        sum(case when dispute_status = 'lost' then amount else 0 end) as dispute_lost_amount
    from {{ ref('stg_stripe__disputes') }}
    group by 1
),

fx as (
    select * from {{ ref('int_fx_rates__daily') }}
),

joined as (
    select
        charges.charge_id,
        charges.payment_intent_id,
        charges.order_id,
        charges.stripe_customer_id,
        charges.created_at as charged_at,
        {{ to_business_date('charges.created_at') }} as charge_date,
        charges.currency,
        charges.amount as gross_amount,
        coalesce(refunds.refunded_amount, 0) as refunded_amount,
        coalesce(refunds.refund_count, 0) as refund_count,
        refunds.last_refunded_at,
        disputes.dispute_status,
        coalesce(disputes.dispute_lost_amount, 0) as dispute_lost_amount
    from charges
    left join refunds on refunds.charge_id = charges.charge_id
    left join disputes on disputes.charge_id = charges.charge_id
)

select
    joined.*,
    joined.gross_amount - joined.refunded_amount as net_amount,
    {{ convert_currency('joined.gross_amount', 'fx_from.units_per_usd', 'fx_aed.units_per_usd') }} as gross_amount_aed,
    {{ convert_currency('joined.gross_amount - joined.refunded_amount', 'fx_from.units_per_usd', 'fx_aed.units_per_usd') }}
        as net_amount_aed,
    {{ convert_currency('joined.gross_amount', 'fx_from.units_per_usd', '1') }} as gross_amount_usd,
    {{ convert_currency('joined.gross_amount - joined.refunded_amount', 'fx_from.units_per_usd', '1') }} as net_amount_usd,
    joined.dispute_status is not null as has_dispute
from joined
left join fx as fx_from
    on fx_from.rate_date = joined.charge_date
        and fx_from.currency = joined.currency
left join fx as fx_aed
    on fx_aed.rate_date = joined.charge_date
        and fx_aed.currency = 'AED'
