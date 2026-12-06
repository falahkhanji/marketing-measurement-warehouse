-- One row per GA4 session (user_pseudo_id + ga_session_id), SYNTHETIC events.
-- session_channel comes from the session's UTMs or click ids. Sessions with no tags can only be
-- classified on a user's first session (from the first-touch traffic_source); later untagged
-- sessions stay 'untagged', because the export has no session-level source for them.
with events as (
    select * from {{ ref('stg_ga4__events') }}
),

sessions as (
    select
        session_key,
        user_pseudo_id,
        ga_session_id,
        min(event_at) as session_start_at,
        max(event_at) as session_end_at,
        min(event_date) as session_date,
        min_by(page_location, event_at) as landing_page_location,
        max(ga_session_number) as ga_session_number,
        max(utm_source) as utm_source,
        max(utm_medium) as utm_medium,
        max(utm_campaign) as utm_campaign,
        max(utm_content) as utm_content,
        max(gclid) as gclid,
        max(fbclid) as fbclid,
        max(user_first_source) as user_first_source,
        max(user_first_medium) as user_first_medium,
        max(device_category) as device_category,
        max(geo_country) as geo_country,
        count(*) as event_count,
        sum(case when event_name = 'page_view' then 1 else 0 end) as page_views,
        sum(case when event_name = 'add_to_cart' then 1 else 0 end) as add_to_carts,
        sum(case when event_name = 'purchase' then 1 else 0 end) as purchase_events,
        max(transaction_id) as transaction_id
    from events
    group by 1, 2, 3
)

select
    sessions.*,
    coalesce(
        {{ channel_from_utm('utm_source', 'utm_medium') }},
        case when gclid is not null then 'google_ads' when fbclid is not null then 'meta_ads' end,
        case
            when ga_session_number = 1 and user_first_medium = 'organic' then 'organic_search'
            when ga_session_number = 1 and user_first_source = '(direct)' then 'direct'
            when ga_session_number = 1 and user_first_medium = 'referral'
                and (lower(user_first_source) like '%instagram.com' or lower(user_first_source) like '%facebook.com') then 'organic_social'
            when ga_session_number = 1 and user_first_medium = 'referral' then 'referral'
        end,
        'untagged'
    ) as session_channel,
    (utm_source is not null or utm_medium is not null or gclid is not null or fbclid is not null) as is_tagged
from sessions
