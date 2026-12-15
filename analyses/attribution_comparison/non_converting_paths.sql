-- Sessions of visitors who never placed a web order, one row per visitor and touch.
-- SYNTHETIC data: path shapes are properties of the simulation.
-- The Markov model needs journeys that end in nothing as well as journeys that end in an order.
-- Each visitor contributes one path: the 30 days up to and including their last session. Visitors
-- whose last session is near the end of the data may have ordered later; nothing here can tell.
with buyers as (
    select distinct ga_client_id
    from {{ ref('int_orders__with_click_ids') }}
    where order_platform = 'web'
        and ga_client_id is not null
),

visitor_sessions as (
    select
        sessions.user_pseudo_id,
        sessions.session_key,
        sessions.session_start_at,
        sessions.session_channel,
        max(sessions.session_start_at) over (partition by sessions.user_pseudo_id) as last_session_at
    from {{ ref('int_sessions') }} as sessions
    left join buyers on buyers.ga_client_id = sessions.user_pseudo_id
    where buyers.ga_client_id is null
)

select
    user_pseudo_id,
    session_key,
    session_start_at,
    session_channel
from visitor_sessions
where session_start_at > {{ dbt.dateadd('day', -1 * var('attribution_window_days'), 'last_session_at') }}
order by user_pseudo_id, session_start_at, session_key
