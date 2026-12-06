-- One row per ad campaign and name it was reported under (type 2 history rebuilt from the
-- daily exports). Google campaign 20481001 was renamed on day 41 of the simulation, so it has
-- two rows. snapshots/snap_ad_campaigns.yml records the same changes going forward.
-- SYNTHETIC data.
with spend as (
    select * from {{ ref('int_ad_spend__unioned') }}
),

versions as (
    select
        platform,
        campaign_id,
        campaign_name,
        max(campaign_type) as campaign_type,
        max(campaign_objective) as campaign_objective,
        min(date_day) as valid_from
    from spend
    group by 1, 2, 3
),

campaign_activity as (
    select
        platform,
        campaign_id,
        min(date_day) as first_reported_date,
        max(date_day) as last_reported_date
    from spend
    group by 1, 2
),

platform_last_day as (
    select platform, max(date_day) as platform_last_reported_date
    from spend
    group by 1
),

dated as (
    select
        versions.*,
        {{ dbt.dateadd('day', -1, "lead(valid_from) over (partition by platform, campaign_id order by valid_from)") }} as valid_to
    from versions
)

select
    cast({{ dbt_utils.generate_surrogate_key(['dated.platform', 'dated.campaign_id', 'dated.campaign_name']) }} as varchar) as campaign_version_key,
    cast(dated.platform as varchar) as platform,
    cast(dated.campaign_id as varchar) as campaign_id,
    cast(dated.campaign_name as varchar) as campaign_name,
    cast(dated.campaign_type as varchar) as campaign_type,
    cast(dated.campaign_objective as varchar) as campaign_objective,
    cast(dated.valid_from as date) as valid_from,
    cast(dated.valid_to as date) as valid_to,
    cast(dated.valid_to is null as boolean) as is_current_name,
    cast(a.first_reported_date as date) as first_reported_date,
    cast(a.last_reported_date as date) as last_reported_date,
    cast(a.last_reported_date < p.platform_last_reported_date as boolean) as is_paused
from dated
inner join campaign_activity as a
    on a.platform = dated.platform and a.campaign_id = dated.campaign_id
inner join platform_last_day as p
    on p.platform = dated.platform
