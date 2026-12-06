-- SYNTHETIC data: Wadi & Weft is a fictional retailer.
with source as (
    select * from {{ source('shop', 'order_lines') }}
)

select
    order_line_id,
    order_id,
    product_id,
    sku,
    quantity,
    unit_price_aed,
    quantity * unit_price_aed as line_amount_aed,
    _file,
    _line,
    _loaded_at
from source
