-- Every ad-level spend row maps to exactly one dim_campaign version on its date, under the name it was reported with.
with spend as (
    select
        ad_spend_id,
        platform,
        campaign_id,
        campaign_name,
        date_day
    from {{ ref('int_ad_spend__unioned') }}
),

matches as (
    select
        spend.ad_spend_id,
        count(c.campaign_version_key) as versions
    from spend
    left join {{ ref('dim_campaign') }} as c
        on c.platform = spend.platform
            and c.campaign_id = spend.campaign_id
            and c.campaign_name = spend.campaign_name
            and spend.date_day >= c.valid_from
            and (c.valid_to is null or spend.date_day <= c.valid_to)
    group by 1
)

select * from matches where versions <> 1
