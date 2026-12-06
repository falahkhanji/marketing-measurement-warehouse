-- One row per currency in scope, with the published USD peg and the average quoted rate.
with quotes as (
    select
        currency,
        avg(units_per_usd) as avg_units_per_usd,
        min(rate_date) as first_quote_date,
        max(rate_date) as last_quote_date
    from {{ ref('fx_rates_daily') }}
    group by 1
)

select
    cast(c.currency_code as varchar) as currency_code,
    cast(c.currency_name as varchar) as currency_name,
    cast(c.minor_unit_digits as integer) as minor_unit_digits,
    cast(c.usd_peg_rate as decimal(12, 6)) as usd_peg_rate,
    cast(q.avg_units_per_usd as decimal(12, 6)) as avg_quoted_units_per_usd,
    cast(q.first_quote_date as date) as first_quote_date,
    cast(q.last_quote_date as date) as last_quote_date
from {{ ref('currencies') }} as c
left join quotes as q on q.currency = c.currency_code
