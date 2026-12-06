{#- Use the custom schema name as is (staging, intermediate, marts, seeds) instead of
    prefixing it with the target schema. One developer, one warehouse per target. -#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}{{ target.schema }}{%- else -%}{{ custom_schema_name | trim }}{%- endif -%}
{%- endmacro %}
