{#- First capture group of a regex, or null. -#}
{% macro regexp_group(column, pattern) -%}{{ return(adapter.dispatch('regexp_group', 'wadi_weft')(column, pattern)) }}{%- endmacro %}

{% macro default__regexp_group(column, pattern) -%}
    nullif(regexp_extract({{ column }}, '{{ pattern }}', 1), '')
{%- endmacro %}

{% macro snowflake__regexp_group(column, pattern) -%}
    regexp_substr({{ column }}, '{{ pattern }}', 1, 1, 'e', 1)
{%- endmacro %}

{#- Stripe amounts are integers in minor units (fils, cents). AED and USD both have 2 decimals. -#}
{% macro minor_to_major(column) -%}
    cast({{ column }} / 100.0 as decimal(14, 2))
{%- endmacro %}
