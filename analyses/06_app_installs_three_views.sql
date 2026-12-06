-- Q6. How many app installs does each ad platform report, and how many does AppsFlyer
-- attribute to it? The last row (channel null) adds the simulation's count of truly paid installs.
-- SYNTHETIC data: the answer is a property of the simulation.
-- The platforms count installs on their own terms, and AppsFlyer loses many iOS paid installs to
-- organic. The truly paid total is read from data/_truth, which exists only for checks like this
-- one and never feeds a mart. It is read on DuckDB only; on other targets the column is null.
with by_channel as (
    select
        channel,
        sum(platform_reported_installs) as platform_reported_installs,
        sum(appsflyer_attributed_installs) as appsflyer_attributed_installs
    from {{ ref('fct_channel_reconciliation') }}
    where channel in ('google_ads', 'meta_ads', 'apple_search_ads', 'organic_app')
    group by channel
),

truth as (
    {% if target.type == 'duckdb' -%}
        select cast(installs_paid_true as bigint) as paid_installs_in_simulation
        from read_json_auto('{{ env_var("WW_DATA_DIR", "data") }}/_truth/summary.json')
    {%- else -%}
        select cast(null as bigint) as paid_installs_in_simulation
    {%- endif %}
)

select
    channel,
    platform_reported_installs,
    appsflyer_attributed_installs,
    cast(null as bigint) as paid_installs_in_simulation
from by_channel

union all

select
    null as channel,
    (select sum(by_channel.platform_reported_installs) from by_channel) as platform_reported_installs,
    (
        select sum(by_channel.appsflyer_attributed_installs) from by_channel
        where by_channel.channel <> 'organic_app'
    ) as appsflyer_attributed_installs,
    paid_installs_in_simulation
from truth

order by channel nulls last
