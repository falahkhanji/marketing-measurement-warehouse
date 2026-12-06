{#- All staged timestamps are UTC with no time zone attached, named *_at. -#}

{#- Unix epoch (seconds or microseconds) to a UTC timestamp. -#}
{% macro epoch_to_utc(column, unit='seconds') -%}{{ return(adapter.dispatch('epoch_to_utc', 'wadi_weft')(column, unit)) }}{%- endmacro %}

{% macro default__epoch_to_utc(column, unit) -%}
    make_timestamp(cast({{ column }} as bigint){% if unit == 'seconds' %} * 1000000{% endif %})
{%- endmacro %}

{% macro snowflake__epoch_to_utc(column, unit) -%}
    to_timestamp_ntz({{ column }}, {{ 0 if unit == 'seconds' else 6 }})
{%- endmacro %}

{#- A timestamp that carries an offset to a plain UTC timestamp. -#}
{% macro to_utc(column) -%}{{ return(adapter.dispatch('to_utc', 'wadi_weft')(column)) }}{%- endmacro %}

{% macro default__to_utc(column) -%}
    ({{ column }} at time zone 'UTC')
{%- endmacro %}

{% macro snowflake__to_utc(column) -%}
    convert_timezone('UTC', {{ column }})::timestamp_ntz
{%- endmacro %}

{#- 'YYYYMMDD' text to a date (GA4 event_date). -#}
{% macro parse_yyyymmdd(column) -%}{{ return(adapter.dispatch('parse_yyyymmdd', 'wadi_weft')(column)) }}{%- endmacro %}

{% macro default__parse_yyyymmdd(column) -%}
    cast(strptime({{ column }}, '%Y%m%d') as date)
{%- endmacro %}

{% macro snowflake__parse_yyyymmdd(column) -%}
    to_date({{ column }}, 'YYYYMMDD')
{%- endmacro %}

{#- ISO-8601 text with an offset ('2026-09-01T02:38:44.000Z') to a plain UTC timestamp. -#}
{% macro iso_to_utc(column) -%}{{ return(adapter.dispatch('iso_to_utc', 'wadi_weft')(column)) }}{%- endmacro %}

{% macro default__iso_to_utc(column) -%}
    (cast({{ column }} as timestamptz) at time zone 'UTC')
{%- endmacro %}

{% macro snowflake__iso_to_utc(column) -%}
    convert_timezone('UTC', to_timestamp_tz({{ column }}))::timestamp_ntz
{%- endmacro %}

{#- A UTC timestamp to the business date (Asia/Dubai by default). -#}
{% macro to_business_date(column, tz=none) -%}{{ return(adapter.dispatch('to_business_date', 'wadi_weft')(column, tz or var('business_timezone'))) }}{%- endmacro %}

{% macro default__to_business_date(column, tz) -%}
    cast((({{ column }} at time zone 'UTC') at time zone '{{ tz }}') as date)
{%- endmacro %}

{% macro snowflake__to_business_date(column, tz) -%}
    cast(convert_timezone('UTC', '{{ tz }}', {{ column }}) as date)
{%- endmacro %}
