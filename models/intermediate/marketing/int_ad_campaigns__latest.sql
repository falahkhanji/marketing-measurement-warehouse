-- One row per ad campaign with its attributes as of the latest export day.
-- This is what snapshots/snap_ad_campaigns.yml records over time. SYNTHETIC data.
with spend as (
    select * from {{ ref('int_ad_spend__unioned') }}
)

select
    platform,
    campaign_id,
    max_by(campaign_name, date_day) as campaign_name,
    max(campaign_type) as campaign_type,
    max(campaign_objective) as campaign_objective,
    max(date_day) as last_reported_date
from spend
group by 1, 2
