{#- Read a scalar from a JSON column. `path` is dot-separated, e.g. 'ecommerce.transaction_id'.
    DuckDB is what CI and local runs use; the Snowflake versions are written but not yet run. -#}
{% macro json_text(column, path) -%}{{ return(adapter.dispatch('json_text', 'wadi_weft')(column, path)) }}{%- endmacro %}

{% macro default__json_text(column, path) -%}
    json_extract_string({{ column }}, '$.{{ path }}')
{%- endmacro %}

{% macro snowflake__json_text(column, path) -%}
    {{ column }}:{{ path }}::varchar
{%- endmacro %}

{#- One GA4 event_params value by key. value_type is int_value or string_value. -#}
{% macro ga4_param(column, key, value_type) -%}{{ return(adapter.dispatch('ga4_param', 'wadi_weft')(column, key, value_type)) }}{%- endmacro %}

{% macro default__ga4_param(column, key, value_type) -%}
    json_extract_string(list_filter(json_extract({{ column }}, '$.event_params[*]'), lambda p: json_extract_string(p, '$.key') = '{{ key }}')[1], '$.value.{{ value_type }}')
{%- endmacro %}

{% macro snowflake__ga4_param(column, key, value_type) -%}
    get(filter({{ column }}:event_params, p -> p:key::varchar = '{{ key }}'), 0):value:{{ value_type }}::varchar
{%- endmacro %}
