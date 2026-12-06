-- One row per storefront order, tied to the marketing touch that brought it, with how the tie
-- was made (match_method). SYNTHETIC data; Stripe stays the source of revenue truth.
--
-- Web orders, in order of evidence strength:
--   gclid         Stripe metadata gclid found in Google's click_view -> that click's campaign
--   fbclid        Stripe metadata fbclid -> Meta, campaign from the UTM (Meta UTMs carry the campaign id)
--   utm           Stripe metadata UTMs (Google UTMs carry the campaign NAME, so both names of a
--                 renamed campaign resolve to its id)
--   ga_client_id  no tags at checkout: the GA client id (from metadata, or from the GA4 purchase
--                 event's user) -> the last tagged GA4 session in the attribution window; with no
--                 tagged session, the latest session if its channel is known (a user's first session
--                 carries its source: organic search, referral, organic social or direct)
--   unmatched     none of the above; unmatched_reason says why
-- App orders:
--   appsflyer_id  Stripe metadata appsflyer_id -> the AppsFlyer install's media source and campaign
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
    select gclid, campaign_id from {{ ref('stg_google_ads__click_view') }}
),

installs as (
    select * from {{ ref('stg_appsflyer__installs') }}
),

all_sessions as (
    select * from {{ ref('int_sessions') }}
),

sessions as (
    select * from all_sessions
    where is_tagged
),

-- every name and id a campaign has been reported under, so UTMs resolve to a campaign id
campaign_lookup as (
    select distinct platform, campaign_name as lookup_value, campaign_id
    from {{ ref('int_ad_spend__unioned') }}
    union
    select distinct platform, campaign_id as lookup_value, campaign_id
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
        {{ channel_from_utm('charges.utm_source', 'charges.utm_medium') }} as utm_channel
    from orders
    inner join charges on charges.order_id = orders.order_id
    left join ga4_purchases on ga4_purchases.order_id = orders.order_id
    left join click_view on click_view.gclid = charges.gclid
),

last_tagged_session as (
    -- pick the whole latest row: max_by() skips nulls, which would mix columns from different sessions
    select
        base.order_id,
        sessions.session_key,
        sessions.session_channel,
        sessions.utm_campaign as session_utm_campaign,
        sessions.gclid as session_gclid
    from base
    inner join sessions
        on sessions.user_pseudo_id = base.ga_client_id
        and sessions.session_start_at <= base.ordered_at
        and sessions.session_start_at > {{ dbt.dateadd('day', -1 * var('attribution_window_days'), 'base.ordered_at') }}
    where base.order_platform = 'web'
    qualify row_number() over (
        partition by base.order_id
        order by sessions.session_start_at desc, sessions.session_key
    ) = 1
),

last_classified_session as (
    -- fallback for orders with no tagged session: the latest session of any kind, if classified
    select
        base.order_id,
        all_sessions.session_key,
        all_sessions.session_channel
    from base
    inner join all_sessions
        on all_sessions.user_pseudo_id = base.ga_client_id
        and all_sessions.session_start_at <= base.ordered_at
        and all_sessions.session_start_at > {{ dbt.dateadd('day', -1 * var('attribution_window_days'), 'base.ordered_at') }}
    where base.order_platform = 'web'
    qualify row_number() over (
        partition by base.order_id
        order by all_sessions.session_start_at desc, all_sessions.session_key
    ) = 1
),

matched as (
    select
        base.*,
        coalesce(last_tagged_session.session_key, last_classified_session.session_key) as matched_session_key,
        installs.appsflyer_id as install_appsflyer_id,
        case
            when base.order_platform <> 'web' then
                case when installs.appsflyer_id is not null then 'appsflyer_id' else 'unmatched' end
            when base.gclid_campaign_id is not null then 'gclid'
            when base.fbclid is not null then 'fbclid'
            when base.utm_channel is not null then 'utm'
            when last_tagged_session.order_id is not null then 'ga_client_id'
            when last_classified_session.session_channel <> 'untagged' then 'ga_client_id'
            else 'unmatched'
        end as match_method,
        case
            when base.order_platform <> 'web' then
                case
                    when base.appsflyer_id is null then 'no_appsflyer_id'
                    when installs.appsflyer_id is null then 'appsflyer_id_not_in_installs'
                end
            when base.gclid_campaign_id is not null or base.fbclid is not null or base.utm_channel is not null
                or last_tagged_session.order_id is not null
                or last_classified_session.session_channel <> 'untagged' then null
            when base.ga_client_id is null then 'no_tags_and_no_ga_client_id'
            else 'no_known_session_channel_in_window'
        end as unmatched_reason,
        {{ channel_from_appsflyer('installs.media_source') }} as appsflyer_channel,
        installs.campaign_id as appsflyer_campaign_id,
        coalesce(last_tagged_session.session_channel, last_classified_session.session_channel) as session_channel,
        last_tagged_session.session_utm_campaign,
        session_click_view.campaign_id as session_gclid_campaign_id
    from base
    left join last_tagged_session on last_tagged_session.order_id = base.order_id
    left join last_classified_session on last_classified_session.order_id = base.order_id
    left join installs on installs.appsflyer_id = base.appsflyer_id
    left join click_view as session_click_view on session_click_view.gclid = last_tagged_session.session_gclid
),

channelled as (
    select
        matched.*,
        case match_method
            when 'gclid' then 'google_ads'
            when 'fbclid' then 'meta_ads'
            when 'utm' then utm_channel
            when 'ga_client_id' then session_channel
            when 'appsflyer_id' then appsflyer_channel
            else 'unattributed'
        end as channel,
        case match_method
            when 'gclid' then gclid_campaign_id
            when 'appsflyer_id' then appsflyer_campaign_id
            when 'ga_client_id' then coalesce(session_gclid_campaign_id, session_utm_campaign)
            else utm_campaign
        end as campaign_lookup_value
    from matched
)

select
    channelled.order_id,
    channelled.order_platform,
    channelled.ordered_at,
    {{ to_business_date('channelled.ordered_at') }} as order_date,
    channelled.customer_id,
    channelled.charge_id,
    channelled.match_method,
    channelled.unmatched_reason,
    channelled.channel,
    campaign_lookup.campaign_id,
    channelled.matched_session_key,
    channelled.ga_client_id,
    channelled.ga_client_id_source,
    channelled.gclid,
    channelled.fbclid,
    channelled.appsflyer_id,
    channelled.utm_source,
    channelled.utm_medium,
    channelled.utm_campaign,
    channelled.utm_content
from channelled
left join campaign_lookup
    on campaign_lookup.platform = channelled.channel
    and campaign_lookup.lookup_value = channelled.campaign_lookup_value
