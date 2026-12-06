-- All ad platforms in one schema, one row per platform, account date and ad (ad group for
-- Apple Search Ads, which reports no ad level). Column names follow Fivetran's ad_reporting
-- package so the native connectors can replace the CSV exports with only a source change.
-- SYNTHETIC data. date_day is each account's own date: Asia/Dubai (Google), America/Los_Angeles
-- (Meta), UTC (Apple Search Ads). Platform-reported conversions are what the platforms claim.
with google as (
    select
        platform,
        date_day,
        account_timezone,
        campaign_id,
        campaign_name,
        campaign_type,
        ad_group_id,
        ad_group_name,
        ad_id,
        cast(null as varchar) as ad_name,
        currency_code,
        impressions,
        clicks,
        spend,
        conversions as platform_conversions,
        conversions_value as platform_conversions_value,
        cast(null as bigint) as reported_app_installs,
        _file
    from {{ ref('stg_google_ads__ad_daily') }}
),

meta as (
    select
        platform,
        date_day,
        account_timezone,
        campaign_id,
        campaign_name,
        cast(null as varchar) as campaign_type,
        ad_group_id,
        ad_group_name,
        ad_id,
        ad_name,
        currency_code,
        impressions,
        clicks,
        spend,
        cast(conversions as decimal(12, 2)) as platform_conversions,
        conversions_value as platform_conversions_value,
        app_installs as reported_app_installs,
        _file
    from {{ ref('stg_meta_ads__ad_daily') }}
),

apple as (
    select
        platform,
        date_day,
        account_timezone,
        campaign_id,
        campaign_name,
        cast(null as varchar) as campaign_type,
        ad_group_id,
        ad_group_name,
        cast(null as varchar) as ad_id,
        cast(null as varchar) as ad_name,
        currency_code,
        impressions,
        clicks,
        spend,
        cast(0 as decimal(12, 2)) as platform_conversions,
        cast(0 as decimal(14, 2)) as platform_conversions_value,
        installs as reported_app_installs,
        _file
    from {{ ref('stg_apple_search_ads__ad_group_daily') }}
),

unioned as (
    select * from google
    union all
    select * from meta
    union all
    select * from apple
),

with_objective as (
    -- The exports carry no objective column. App campaigns are Google MULTI_CHANNEL, any Meta
    -- campaign that reports app installs, and every Apple Search Ads campaign.
    select
        unioned.*,
        case
            when
                max(
                    case
                        when platform = 'apple_search_ads' then 1
                        when campaign_type = 'MULTI_CHANNEL' then 1
                        when reported_app_installs > 0 then 1
                        else 0
                    end
                ) over (partition by platform, campaign_id) = 1
                then 'app'
            else 'web'
        end as campaign_objective
    from unioned
),

fx as (
    select * from {{ ref('int_fx_rates__daily') }}
)

select
    {{ dbt_utils.generate_surrogate_key(['w.platform', 'w.date_day', 'w.ad_group_id', 'w.ad_id']) }} as ad_spend_id,
    w.platform,
    w.date_day,
    w.account_timezone,
    w.campaign_id,
    w.campaign_name,
    w.campaign_type,
    w.campaign_objective,
    w.ad_group_id,
    w.ad_group_name,
    w.ad_id,
    w.ad_name,
    w.currency_code,
    w.impressions,
    w.clicks,
    w.spend,
    {{ convert_currency('w.spend', 'fx_from.units_per_usd', 'fx_aed.units_per_usd') }} as spend_aed,
    {{ convert_currency('w.spend', 'fx_from.units_per_usd', '1') }} as spend_usd,
    case when w.campaign_objective = 'web' then w.platform_conversions else 0 end as platform_reported_purchases,
    case when w.campaign_objective = 'web' then w.platform_conversions_value else 0 end as platform_reported_purchase_value,
    {{ convert_currency(
        "case when w.campaign_objective = 'web' then w.platform_conversions_value else 0 end",
        'fx_from.units_per_usd',
        'fx_aed.units_per_usd'
    ) }} as platform_reported_purchase_value_aed,
    case
        when w.campaign_objective <> 'app' then 0
        when w.platform = 'google_ads' then w.platform_conversions
        else w.reported_app_installs
    end as platform_reported_installs,
    w._file
from with_objective as w
left join fx as fx_from
    on fx_from.rate_date = w.date_day
        and fx_from.currency = w.currency_code
left join fx as fx_aed
    on fx_aed.rate_date = w.date_day
        and fx_aed.currency = 'AED'
