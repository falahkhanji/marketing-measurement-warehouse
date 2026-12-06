-- One row per storefront order, tied to the marketing touch that brought it, with how the tie
-- was made (match_method). SYNTHETIC data; Stripe stays the source of revenue truth.
--
-- Rule: last non-direct touch within the attribution window (var attribution_window_days).
--
-- Web orders:
--   1. If the order links to a GA client id (Stripe metadata, or the user on the GA4 purchase
--      event) and that client has a non-direct GA4 session in the window, the latest such session
--      decides the channel. GA4 sees every visit, including organic ones after an ad click, which
--      the storefront's UTM cookie misses.
--   2. Otherwise the Stripe metadata decides: gclid (via click_view), then fbclid, then UTMs.
--   3. A client whose only sessions in the window are direct gets channel direct.
--   4. Anything else is unattributed.
--   match_method names the strongest id that supports the chosen channel: gclid, fbclid or utm
--   when the checkout metadata agrees with it, ga_client_id when only GA4 does, unmatched when
--   nothing does.
-- App orders:
--   appsflyer_id  Stripe metadata appsflyer_id -> the AppsFlyer install's media source and campaign
--
-- Campaign: from the click id (click_view for gclid) or the UTM campaign. Google UTMs carry the
-- campaign NAME, so every name a campaign was reported under resolves to its id (renames).
with orders as (
    select * from {{ ref('stg_shop__orders') }}
),

charges as (
    select * from {{ ref('stg_stripe__charges') }}
    where charge_status = 'succeeded'
),

ga4_purchases as (
    select
        transaction_id as order_id,
        min(user_pseudo_id) as user_pseudo_id
    from {{ ref('stg_ga4__events') }}
    where event_name = 'purchase'
        and transaction_id is not null
    group by 1
),

click_view as (
    select
        gclid,
        campaign_id
    from {{ ref('stg_google_ads__click_view') }}
),

installs as (
    select * from {{ ref('stg_appsflyer__installs') }}
),

sessions as (
    select * from {{ ref('int_sessions') }}
),

campaign_lookup as (
    select distinct
        platform,
        campaign_name as lookup_value,
        campaign_id
    from {{ ref('int_ad_spend__unioned') }}
    union
    select distinct
        platform,
        campaign_id as lookup_value,
        campaign_id
    from {{ ref('int_ad_spend__unioned') }}
),

base as (
    select
        orders.order_id,
        orders.order_platform,
        orders.ordered_at,
        orders.customer_id,
        charges.charge_id,
        charges.utm_source,
        charges.utm_medium,
        charges.utm_campaign,
        charges.utm_content,
        charges.gclid,
        charges.fbclid,
        charges.appsflyer_id,
        coalesce(charges.ga_client_id, ga4_purchases.user_pseudo_id) as ga_client_id,
        case
            when charges.ga_client_id is not null then 'stripe_metadata'
            when ga4_purchases.user_pseudo_id is not null then 'ga4_purchase_event'
        end as ga_client_id_source,
        click_view.campaign_id as gclid_campaign_id,
        -- the channel the checkout metadata points to on its own
        case
            when click_view.campaign_id is not null then 'google_ads'
            when charges.fbclid is not null then 'meta_ads'
            else {{ channel_from_utm('charges.utm_source', 'charges.utm_medium') }}
        end as metadata_channel
    from orders
    inner join charges on charges.order_id = orders.order_id
    left join ga4_purchases on ga4_purchases.order_id = orders.order_id
    left join click_view on click_view.gclid = charges.gclid
),

window_sessions as (
    select
        base.order_id,
        sessions.session_key,
        sessions.session_start_at,
        sessions.session_channel,
        sessions.utm_campaign,
        sessions.gclid
    from base
    inner join sessions
        on sessions.user_pseudo_id = base.ga_client_id
            and sessions.session_start_at <= base.ordered_at
            and sessions.session_start_at > {{ dbt.dateadd('day', -1 * var('attribution_window_days'), 'base.ordered_at') }}
    where base.order_platform = 'web'
),

last_non_direct_session as (
    -- whole latest row (max_by() skips nulls and would mix columns across sessions)
    select *
    from window_sessions
    where session_channel <> 'direct'
    qualify row_number() over (partition by order_id order by session_start_at desc, session_key asc) = 1
),

last_direct_session as (
    select *
    from window_sessions
    where session_channel = 'direct'
    qualify row_number() over (partition by order_id order by session_start_at desc, session_key asc) = 1
),

decided as (
    select
        base.*,
        nd.session_key as nd_session_key,
        nd.session_channel as nd_channel,
        nd.utm_campaign as nd_utm_campaign,
        nd_click_view.campaign_id as nd_gclid_campaign_id,
        d.session_key as direct_session_key,
        installs.appsflyer_id as install_appsflyer_id,
        {{ channel_from_appsflyer('installs.media_source') }} as appsflyer_channel,
        installs.campaign_id as appsflyer_campaign_id,
        case
            when base.order_platform <> 'web'
                then
                    case
                        when installs.appsflyer_id is not null then {{ channel_from_appsflyer('installs.media_source') }} else
                            'unattributed'
                    end
            when nd.session_key is not null then nd.session_channel
            when base.metadata_channel is not null then base.metadata_channel
            when d.session_key is not null then 'direct'
            else 'unattributed'
        end as channel
    from base
    left join last_non_direct_session as nd on nd.order_id = base.order_id
    left join last_direct_session as d on d.order_id = base.order_id
    left join click_view as nd_click_view on nd_click_view.gclid = nd.gclid
    left join installs on installs.appsflyer_id = base.appsflyer_id
),

methoded as (
    select
        decided.*,
        case
            when order_platform <> 'web'
                then
                    case when install_appsflyer_id is not null then 'appsflyer_id' else 'unmatched' end
            when channel = 'unattributed' then 'unmatched'
            when channel = metadata_channel and gclid_campaign_id is not null then 'gclid'
            when channel = metadata_channel and fbclid is not null then 'fbclid'
            when channel = metadata_channel then 'utm'
            else 'ga_client_id'
        end as match_method,
        case
            when order_platform <> 'web' then appsflyer_campaign_id
            -- checkout metadata first when it agrees with the channel; the GA4 session fills gaps
            -- (an fbclid with no utm_campaign)
            when channel = metadata_channel
                then coalesce(gclid_campaign_id, utm_campaign, nd_gclid_campaign_id, nd_utm_campaign)
            else coalesce(nd_gclid_campaign_id, nd_utm_campaign)
        end as campaign_lookup_value
    from decided
)

select
    methoded.order_id,
    methoded.order_platform,
    methoded.ordered_at,
    {{ to_business_date('methoded.ordered_at') }} as order_date,
    methoded.customer_id,
    methoded.charge_id,
    methoded.match_method,
    case
        when methoded.match_method <> 'unmatched' then null
        when methoded.order_platform <> 'web'
            then
                case when methoded.appsflyer_id is null then 'no_appsflyer_id' else 'appsflyer_id_not_in_installs' end
        when methoded.ga_client_id is null then 'no_tags_and_no_ga_client_id'
        else 'no_session_in_window'
    end as unmatched_reason,
    methoded.channel,
    campaign_lookup.campaign_id,
    case
        when methoded.channel = 'direct' then methoded.direct_session_key
        else methoded.nd_session_key
    end as matched_session_key,
    methoded.metadata_channel,
    methoded.ga_client_id,
    methoded.ga_client_id_source,
    methoded.gclid,
    methoded.fbclid,
    methoded.appsflyer_id,
    methoded.utm_source,
    methoded.utm_medium,
    methoded.utm_campaign,
    methoded.utm_content
from methoded
left join campaign_lookup
    on campaign_lookup.platform = methoded.channel
        and campaign_lookup.lookup_value = methoded.campaign_lookup_value
