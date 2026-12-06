{{ config(severity='warn', enabled=(target.type == 'duckdb'), tags=['simulation_truth']) }}
-- Compares verified paid web orders per channel with the generator's ground truth
-- (data/_truth, which never feeds a model). Warns rather than fails: the truth records touches
-- the GA4 export can't show, such as an organic search visit after a paid click.
with truth as (
    select true_channel as channel, count(*) as truth_orders
    from read_csv('{{ env_var("WW_DATA_DIR", "data") }}/_truth/orders_truth.csv')
    where source_platform = 'web' and true_channel in ('google_ads', 'meta_ads')
    group by 1
),

warehouse as (
    select channel, sum(verified_web_orders) as warehouse_orders
    from {{ ref('fct_channel_reconciliation') }}
    where channel in ('google_ads', 'meta_ads')
    group by 1
)

select truth.channel, truth.truth_orders, warehouse.warehouse_orders
from truth
full outer join warehouse on warehouse.channel = truth.channel
where coalesce(truth.truth_orders, 0) <> coalesce(warehouse.warehouse_orders, 0)
