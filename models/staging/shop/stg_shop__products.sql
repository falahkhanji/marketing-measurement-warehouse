-- SYNTHETIC data: Wadi & Weft is a fictional retailer.
with source as (
    select * from {{ source('shop', 'products') }}
)

select
    product_id,
    sku,
    title as product_title,
    category as product_category,
    price_aed,
    _file,
    _line,
    _loaded_at
from source
