-- One row per calendar date. Weekend days come from var weekend_day_numbers (Fri-Sat by default,
-- as simulated; the UAE has used Sat-Sun since 2022, Saudi Arabia keeps Fri-Sat).
with spine as (
    {{ dbt_utils.date_spine(
        datepart='day',
        start_date="cast('" ~ var('calendar_start') ~ "' as date)",
        end_date="cast('" ~ var('calendar_end') ~ "' as date)"
    ) }}
),

dates as (
    select cast(date_day as date) as date_day from spine
)

select
    cast(date_day as date) as date_day,
    cast({{ dbt.date_trunc('week', 'date_day') }} as date) as week_start_date,
    cast({{ dbt.date_trunc('month', 'date_day') }} as date) as month_start_date,
    cast(extract(year from date_day) as integer) as year_number,
    cast(extract(month from date_day) as integer) as month_number,
    cast(dayofweek(date_day) as integer) as day_of_week_number,  -- 0 = Sunday
    cast(dayofweek(date_day) in ({{ var('weekend_day_numbers') | join(', ') }}) as boolean) as is_weekend
from dates
