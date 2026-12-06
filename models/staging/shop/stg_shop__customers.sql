-- SYNTHETIC data: Wadi & Weft is a fictional retailer.
with source as (
    select * from {{ source('shop', 'customers') }}
)

select
    customer_id,
    {{ to_utc('created_at') }} as created_at,
    email_sha256,
    upper(country_code) as country_code,
    city,
    signup_platform,
    accepts_marketing,
    _file,
    _line,
    _loaded_at
from source
