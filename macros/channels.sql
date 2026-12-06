{#- One place that turns UTMs and AppsFlyer media sources into the warehouse's channel names (seeds/channels.csv). -#}
{% macro channel_from_utm(source, medium) -%}
    case
        when lower({{ source }}) = 'google' and lower({{ medium }}) in ('cpc', 'ppc', 'paid_search') then 'google_ads'
        when lower({{ source }}) in ('facebook', 'instagram', 'fb', 'ig', 'meta')
             and lower({{ medium }}) in ('paid_social', 'cpc', 'paid') then 'meta_ads'
        when lower({{ medium }}) = 'email' then 'email'
        when {{ source }} is not null or {{ medium }} is not null then 'other_tagged'
    end
{%- endmacro %}

{% macro channel_from_appsflyer(media_source) -%}
    case {{ media_source }}
        when 'googleadwords_int' then 'google_ads'
        when 'Facebook Ads' then 'meta_ads'
        when 'Apple Search Ads' then 'apple_search_ads'
        when 'organic' then 'organic_app'
        else 'unattributed'
    end
{%- endmacro %}
