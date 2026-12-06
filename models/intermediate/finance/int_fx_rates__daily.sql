-- One row per calendar date and currency, units per USD.
-- The FX seed (SYNTHETIC quotes around the published pegs) starts on 2026-09-01, but Meta's
-- Los Angeles account dates begin on 2026-08-31. Each date takes the latest quote on or before it,
-- and dates before the first quote take the first quote.
with spine as (
    {{ dbt_utils.date_spine(
        datepart='day',
        start_date="cast('" ~ var('calendar_start') ~ "' as date)",
        end_date="cast('" ~ var('calendar_end') ~ "' as date)"
    ) }}
),

dates as (
    select cast(date_day as date) as rate_date from spine
),

currencies as (
    select distinct currency from {{ ref('fx_rates_daily') }}
),

quotes as (
    select
        rate_date,
        currency,
        units_per_usd
    from {{ ref('fx_rates_daily') }}
),

filled as (
    select
        d.rate_date,
        c.currency,
        q.units_per_usd as quoted_units_per_usd,
        last_value(q.units_per_usd ignore nulls) over (
            partition by c.currency order by d.rate_date
            rows between unbounded preceding and current row
        ) as carried_forward,
        first_value(q.units_per_usd ignore nulls) over (
            partition by c.currency order by d.rate_date
            rows between current row and unbounded following
        ) as carried_back
    from dates as d
    cross join currencies as c
    left join quotes as q
        on q.rate_date = d.rate_date
            and q.currency = c.currency
)

select
    rate_date,
    currency,
    cast(coalesce(carried_forward, carried_back) as decimal(12, 6)) as units_per_usd,
    quoted_units_per_usd is not null as is_quoted
from filled
