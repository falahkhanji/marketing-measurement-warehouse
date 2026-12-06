{{ config(severity='error', enabled=(target.type == 'duckdb'), tags=['simulation_truth']) }}
-- The ratio of platform-claimed to verified paid web orders should reproduce the over-reporting
-- the generator built in (data/_truth/summary.json), within 0.005.
with truth as (
    select cast(over_reporting_ratio_web_orders as double) as truth_ratio
    from read_json_auto('{{ env_var("WW_DATA_DIR", "data") }}/_truth/summary.json')
),

warehouse as (
    select
        sum(platform_reported_web_purchases)
        / nullif(sum(case when channel in ('google_ads', 'meta_ads') then verified_web_orders end), 0) as warehouse_ratio
    from {{ ref('fct_channel_reconciliation') }}
)

select
    truth.truth_ratio,
    round(warehouse.warehouse_ratio, 4) as warehouse_ratio
from truth cross join warehouse
where abs(truth.truth_ratio - warehouse.warehouse_ratio) > 0.005
