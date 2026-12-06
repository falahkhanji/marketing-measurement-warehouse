-- One row per marketing channel, from the reference seed.
select
    cast(channel as varchar) as channel,
    cast(channel_name as varchar) as channel_name,
    cast(channel_group as varchar) as channel_group,
    cast(is_paid as boolean) as is_paid,
    cast(ad_platform as varchar) as ad_platform
from {{ ref('channels') }}
