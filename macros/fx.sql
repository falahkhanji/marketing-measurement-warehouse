{#- Convert an amount between currencies with rates expressed as units per USD:
    amount / from_units_per_usd * to_units_per_usd. Pass the rate columns from int_fx_rates__daily. -#}
{% macro convert_currency(amount, from_units_per_usd, to_units_per_usd) -%}
    cast(({{ amount }}) / {{ from_units_per_usd }} * {{ to_units_per_usd }} as decimal(18, 2))
{%- endmacro %}
