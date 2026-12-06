-- Q9. Google campaign 20481001 was renamed from GS_Brand_UAE to "Search | Brand | AE" partway
-- through the window, and Google UTMs carry the campaign name. How many of its orders would a
-- report lose if it joined orders to campaigns on name instead of id?
-- SYNTHETIC data: the answer is a property of the simulation.
-- Three ways to join each order's utm_campaign to dim_campaign:
--   current name only:  matches the current name and nothing else
--   name valid on the order date:  the SCD2 version in force when the order was placed
--   any name the campaign has had:  what the warehouse does (it then keys on campaign_id)
-- Orders that reached the campaign through a gclid with no UTM are counted separately.
with orders as (
    select
        orders.order_id,
        orders.order_date,
        attribution.utm_campaign
    from {{ ref('fct_orders') }} as orders
    inner join {{ ref('int_orders__with_click_ids') }} as attribution
        on attribution.order_id = orders.order_id
    where orders.campaign_id = '20481001'
),

versions as (
    select * from {{ ref('dim_campaign') }}
    where platform = 'google_ads'
        and campaign_id = '20481001'
),

per_order as (
    select
        orders.order_id,
        orders.utm_campaign,
        max(case when versions.is_current_name and versions.campaign_name = orders.utm_campaign then 1 else 0 end)
            as matches_current_name,
        max(
            case
                when versions.campaign_name = orders.utm_campaign
                    and orders.order_date >= versions.valid_from
                    and (versions.valid_to is null or orders.order_date <= versions.valid_to)
                    then 1
                else 0
            end
        ) as matches_name_on_order_date,
        max(case when versions.campaign_name = orders.utm_campaign then 1 else 0 end) as matches_any_name
    from orders
    cross join versions
    group by 1, 2
)

select
    count(*) as orders_on_campaign,
    sum(case when utm_campaign is null then 1 else 0 end) as orders_via_gclid_without_utm,
    sum(case when utm_campaign = 'GS_Brand_UAE' then 1 else 0 end) as orders_tagged_old_name,
    sum(case when utm_campaign = 'Search | Brand | AE' then 1 else 0 end) as orders_tagged_new_name,
    sum(matches_current_name) as join_on_current_name,
    sum(matches_name_on_order_date) as join_on_name_valid_on_order_date,
    sum(matches_any_name) as join_on_any_name
from per_order
