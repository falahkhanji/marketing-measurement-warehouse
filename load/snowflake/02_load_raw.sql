-- Load the SYNTHETIC Wadi & Weft files into RAW.
-- Run with Snowflake CLI or SnowSQL from the repo root (PUT doesn't run in a worksheet):
--   snow sql -f load/snowflake/02_load_raw.sql
-- Each raw table keeps _file and _line, the way Fivetran's file connectors land files,
-- so staging can de-duplicate the repeated Meta export.

use role loader;
use warehouse loading;
use database raw;

create schema if not exists files;
-- match_by_column_name loads by header name; the tables also carry _file, _line and _loaded_at,
-- so the column counts differ by design. Column defaults don't apply under match_by_column_name, so those
-- loads set _loaded_at from metadata$start_scan_time explicitly
create or replace file format files.csv_header type = csv parse_header = true
  field_optionally_enclosed_by = '"' null_if = ('') empty_field_as_null = true
  error_on_column_count_mismatch = false;
create or replace file format files.csv_skip1 type = csv skip_header = 1
  field_optionally_enclosed_by = '"' null_if = ('') empty_field_as_null = true;
create or replace file format files.csv_google_ads type = csv skip_header = 3   -- 2 title rows + header
  field_optionally_enclosed_by = '"' null_if = ('') empty_field_as_null = true;
create or replace file format files.ndjson type = json compression = gzip;
create or replace stage files.ww_stage;

put file://data/shop/*.csv              @files.ww_stage/shop/ auto_compress = true overwrite = true;
put file://data/stripe/*.csv            @files.ww_stage/stripe/ auto_compress = true overwrite = true;
put file://data/appsflyer/*.csv         @files.ww_stage/appsflyer/ auto_compress = true overwrite = true;
put file://data/google_ads/*.csv        @files.ww_stage/google_ads/ auto_compress = true overwrite = true;
put file://data/meta_ads/*.csv          @files.ww_stage/meta_ads/ auto_compress = true overwrite = true;
put file://data/apple_search_ads/*.csv  @files.ww_stage/apple_search_ads/ auto_compress = true overwrite = true;
put file://data/ga4/*.ndjson.gz         @files.ww_stage/ga4/ auto_compress = false overwrite = true;

-- ---------------------------------------------------------------- storefront
create schema if not exists shop;
create or replace table shop.customers (customer_id number, created_at timestamp_tz, email_sha256 varchar,
  country_code varchar(2), city varchar, signup_platform varchar, accepts_marketing boolean,
  _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());
create or replace table shop.products (product_id number, sku varchar, title varchar, category varchar, price_aed number(10,2),
  _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());
create or replace table shop.orders (order_id varchar, order_number number, customer_id number, created_at timestamp_tz,
  source_platform varchar, country_code varchar(2), currency varchar(3), subtotal_aed number(12,2), discount_aed number(12,2),
  shipping_aed number(12,2), tax_aed number(12,2), total_aed number(12,2), total_presentment number(12,2),
  financial_status varchar, landing_utm_source varchar, landing_utm_medium varchar, landing_utm_campaign varchar,
  _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());
create or replace table shop.order_lines (order_line_id varchar, order_id varchar, product_id number, sku varchar,
  quantity number, unit_price_aed number(10,2), _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());

-- ---------------------------------------------------------------- stripe (API object shape; created is epoch seconds)
create schema if not exists stripe;
create or replace table stripe.customers (id varchar, created number, email varchar, address_country varchar, metadata variant,
  _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());
create or replace table stripe.payment_intents (id varchar, created number, amount number, currency varchar, customer varchar,
  status varchar, metadata variant, _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());
create or replace table stripe.charges (id varchar, payment_intent varchar, created number, amount number, amount_refunded number,
  currency varchar, customer varchar, status varchar, paid boolean, failure_code varchar, billing_country varchar, metadata variant,
  _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());
create or replace table stripe.refunds (id varchar, charge varchar, payment_intent varchar, amount number, currency varchar,
  created number, status varchar, reason varchar, _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());
create or replace table stripe.disputes (id varchar, charge varchar, payment_intent varchar, amount number, currency varchar,
  created number, reason varchar, status varchar, _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());

-- ---------------------------------------------------------------- appsflyer raw data reports
create schema if not exists appsflyer;
create or replace table appsflyer.installs (appsflyer_id varchar, install_time timestamp_ntz, attributed_touch_type varchar,
  attributed_touch_time timestamp_ntz, media_source varchar, channel varchar, campaign varchar, campaign_id varchar,
  adset varchar, adset_id varchar, ad_id varchar, platform varchar, country_code varchar, app_id varchar,
  is_retargeting boolean, customer_user_id varchar, _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());
create or replace table appsflyer.in_app_events (appsflyer_id varchar, event_time timestamp_ntz, event_name varchar,
  event_revenue number(12,2), event_revenue_currency varchar, event_value variant, install_time timestamp_ntz,
  media_source varchar, campaign varchar, campaign_id varchar, platform varchar, country_code varchar, customer_user_id varchar,
  _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());

-- ---------------------------------------------------------------- ad exports (Fivetran-style snake_case names)
create schema if not exists google_ads_files;
create or replace table google_ads_files.ad_report (day date, campaign_id varchar, campaign varchar, campaign_type varchar,
  ad_group_id varchar, ad_group varchar, ad_id varchar, currency_code varchar, impr number, clicks number, cost number(14,2),
  conversions number(12,2), conv_value number(14,2), _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());
create or replace table google_ads_files.click_view (gclid varchar, click_date date, click_timestamp_account_tz timestamp_tz,
  campaign_id varchar, ad_group_id varchar, ad_id varchar, device varchar,
  _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());
create schema if not exists meta_ads_files;
create or replace table meta_ads_files.ads_export (reporting_starts date, reporting_ends date, day date, campaign_name varchar,
  campaign_id varchar, ad_set_name varchar, ad_set_id varchar, ad_name varchar, ad_id varchar, currency varchar,
  amount_spent_usd number(14,2), impressions number, link_clicks number, purchases number, purchases_conversion_value number(14,2),
  app_installs number, attribution_setting varchar, _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());
create schema if not exists apple_search_ads_files;
create or replace table apple_search_ads_files.campaign_report (date date, campaign_id varchar, campaign_name varchar,
  ad_group_id varchar, ad_group_name varchar, currency varchar, spend number(14,2), impressions number, taps number,
  installs number, _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());

-- ---------------------------------------------------------------- ga4 export (one VARIANT per event, like the export table)
create schema if not exists ga4;
create or replace table ga4.events (event variant,
  _file varchar, _line number, _loaded_at timestamp_tz default current_timestamp());

-- ---------------------------------------------------------------- copy
copy into shop.customers   from @files.ww_stage/shop/customers.csv.gz   file_format = files.csv_header match_by_column_name = case_insensitive include_metadata = (_file = metadata$filename, _line = metadata$file_row_number, _loaded_at = metadata$start_scan_time);
copy into shop.products    from @files.ww_stage/shop/products.csv.gz    file_format = files.csv_header match_by_column_name = case_insensitive include_metadata = (_file = metadata$filename, _line = metadata$file_row_number, _loaded_at = metadata$start_scan_time);
copy into shop.orders      from @files.ww_stage/shop/orders.csv.gz      file_format = files.csv_header match_by_column_name = case_insensitive include_metadata = (_file = metadata$filename, _line = metadata$file_row_number, _loaded_at = metadata$start_scan_time);
copy into shop.order_lines from @files.ww_stage/shop/order_lines.csv.gz file_format = files.csv_header match_by_column_name = case_insensitive include_metadata = (_file = metadata$filename, _line = metadata$file_row_number, _loaded_at = metadata$start_scan_time);

copy into stripe.customers (id, created, email, address_country, metadata, _file, _line)
  from (select $1, $2, $3, $4, parse_json($5), metadata$filename, metadata$file_row_number from @files.ww_stage/stripe/customers.csv.gz) file_format = files.csv_skip1;
copy into stripe.payment_intents (id, created, amount, currency, customer, status, metadata, _file, _line)
  from (select $1, $2, $3, $4, $5, $6, parse_json($7), metadata$filename, metadata$file_row_number from @files.ww_stage/stripe/payment_intents.csv.gz) file_format = files.csv_skip1;
copy into stripe.charges (id, payment_intent, created, amount, amount_refunded, currency, customer, status, paid, failure_code, billing_country, metadata, _file, _line)
  from (select $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, parse_json($12), metadata$filename, metadata$file_row_number from @files.ww_stage/stripe/charges.csv.gz) file_format = files.csv_skip1;
copy into stripe.refunds  from @files.ww_stage/stripe/refunds.csv.gz  file_format = files.csv_header match_by_column_name = case_insensitive include_metadata = (_file = metadata$filename, _line = metadata$file_row_number, _loaded_at = metadata$start_scan_time);
copy into stripe.disputes from @files.ww_stage/stripe/disputes.csv.gz file_format = files.csv_header match_by_column_name = case_insensitive include_metadata = (_file = metadata$filename, _line = metadata$file_row_number, _loaded_at = metadata$start_scan_time);

copy into appsflyer.installs from @files.ww_stage/appsflyer/installs.csv.gz file_format = files.csv_header match_by_column_name = case_insensitive include_metadata = (_file = metadata$filename, _line = metadata$file_row_number, _loaded_at = metadata$start_scan_time);
copy into appsflyer.in_app_events (appsflyer_id, event_time, event_name, event_revenue, event_revenue_currency, event_value, install_time, media_source, campaign, campaign_id, platform, country_code, customer_user_id, _file, _line)
  from (select $1, $2, $3, $4, $5, try_parse_json($6), $7, $8, $9, $10, $11, $12, $13, metadata$filename, metadata$file_row_number from @files.ww_stage/appsflyer/in_app_events.csv.gz) file_format = files.csv_skip1;

copy into google_ads_files.ad_report (day, campaign_id, campaign, campaign_type, ad_group_id, ad_group, ad_id, currency_code, impr, clicks, cost, conversions, conv_value, _file, _line)
  from (select $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, metadata$filename, metadata$file_row_number from @files.ww_stage/google_ads/)
  pattern = '.*ad_report_.*' file_format = files.csv_google_ads;
copy into google_ads_files.click_view from @files.ww_stage/google_ads/ pattern = '.*click_view_.*'
  file_format = files.csv_header match_by_column_name = case_insensitive include_metadata = (_file = metadata$filename, _line = metadata$file_row_number, _loaded_at = metadata$start_scan_time);
copy into meta_ads_files.ads_export (reporting_starts, reporting_ends, day, campaign_name, campaign_id, ad_set_name, ad_set_id, ad_name, ad_id, currency, amount_spent_usd, impressions, link_clicks, purchases, purchases_conversion_value, app_installs, attribution_setting, _file, _line)
  from (select $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, metadata$filename, metadata$file_row_number from @files.ww_stage/meta_ads/)
  file_format = files.csv_skip1;
copy into apple_search_ads_files.campaign_report (date, campaign_id, campaign_name, ad_group_id, ad_group_name, currency, spend, impressions, taps, installs, _file, _line)
  from (select $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, metadata$filename, metadata$file_row_number from @files.ww_stage/apple_search_ads/)
  file_format = files.csv_skip1;

copy into ga4.events (event, _file, _line)
  from (select $1, metadata$filename, metadata$file_row_number from @files.ww_stage/ga4/) file_format = files.ndjson;

-- quick check: expected row counts are in validate/last_run.txt
select 'shop.orders' t, count(*) n from shop.orders union all
select 'stripe.charges', count(*) from stripe.charges union all
select 'appsflyer.installs', count(*) from appsflyer.installs union all
select 'google_ads_files.ad_report', count(*) from google_ads_files.ad_report union all
select 'meta_ads_files.ads_export', count(*) from meta_ads_files.ads_export union all
select 'ga4.events', count(*) from ga4.events;
