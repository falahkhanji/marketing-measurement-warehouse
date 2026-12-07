# Raw data dictionary: Wadi & Weft (fictional)

All of this data is synthetic. Wadi & Weft is a fictional Dubai retailer selling apparel and homeware on the web and in iOS and Android apps, to the UAE and Saudi Arabia. A seeded generator (`generator/generate.py`, parameters in `generator/config.yaml`) writes every file. No row describes a real person, order, campaign or company. Emails use the reserved `example.invalid` domain and are stored only as SHA-256 hashes; the website uses `wadiandweft.example`.

Window: 1 September to 29 November 2026 (90 days, Asia/Dubai business dates). Row counts are from the committed run (seed 20261206).

## How the sources join

```mermaid
erDiagram
  SHOP_CUSTOMERS ||--o{ SHOP_ORDERS : places
  SHOP_ORDERS ||--|{ SHOP_ORDER_LINES : contains
  SHOP_PRODUCTS ||--o{ SHOP_ORDER_LINES : sold_as
  SHOP_ORDERS ||--|| STRIPE_PAYMENT_INTENTS : "metadata.order_id"
  STRIPE_PAYMENT_INTENTS ||--|{ STRIPE_CHARGES : payment_intent
  STRIPE_CHARGES ||--o{ STRIPE_REFUNDS : charge
  STRIPE_CHARGES ||--o| STRIPE_DISPUTES : charge
  STRIPE_CHARGES }o--o| GOOGLE_CLICK_VIEW : "metadata.gclid"
  STRIPE_CHARGES }o--o| GA4_EVENTS : "metadata.ga_client_id = user_pseudo_id"
  SHOP_ORDERS ||--o| GA4_EVENTS : "order_id = ecommerce.transaction_id"
  STRIPE_CHARGES }o--o| APPSFLYER_INSTALLS : "metadata.appsflyer_id"
  APPSFLYER_INSTALLS ||--o{ APPSFLYER_IN_APP_EVENTS : appsflyer_id
  APPSFLYER_INSTALLS }o--o| SHOP_CUSTOMERS : "customer_user_id"
  GOOGLE_AD_REPORT }o--|| GOOGLE_CLICK_VIEW : "campaign_id, ad_group_id, ad_id"
```

Ad exports are aggregates by day and ad. They join to orders only through campaign ids (from UTMs, the click view or AppsFlyer), never through a person.

## Tables

| Source folder | Table | Real-world shape it mimics | Grain | Key | Rows |
| --- | --- | --- | --- | --- | --- |
| shop | customers | Storefront customer export | One customer (web buyer or app registrant) | customer_id | 6,690 |
| shop | products | Storefront catalog | One product | product_id | 40 |
| shop | orders | Storefront order export | One order | order_id | 3,244 |
| shop | order_lines | Storefront line items | One product on one order | order_line_id | 5,486 |
| stripe | customers | Stripe Customer objects | One Stripe customer | id | 6,690 |
| stripe | payment_intents | Stripe PaymentIntent objects | One checkout payment | id | 3,244 |
| stripe | charges | Stripe Charge objects | One charge attempt (incl. declines) | id | 3,326 |
| stripe | refunds | Stripe Refund objects | One refund | id | 118 |
| stripe | disputes | Stripe Dispute objects | One dispute | id | 9 |
| google_ads | ad_report_*.csv | Google Ads UI "Ad report" weekly export | Day (Asia/Dubai) × ad | day + ad_id | 1,440 |
| google_ads | click_view_*.csv | Google Ads API click_view report | One click with a gclid | gclid | 30,968 |
| meta_ads | meta_ads_export_*.csv | Ads Manager weekly export | Day (America/Los_Angeles) × ad | day + ad_id, per file | 1,446 |
| apple_search_ads | asa_report_*.csv | Apple Search Ads campaign report | Day (UTC) × ad group | date + ad_group_id | 182 |
| appsflyer | installs | AppsFlyer raw data: installs | One install | appsflyer_id | 11,977 |
| appsflyer | in_app_events | AppsFlyer raw data: in-app events | One event | appsflyer_id + event_time + event_name | 6,396 |
| ga4 | events_YYYYMMDD.ndjson.gz | GA4 BigQuery export daily tables | One event | user_pseudo_id + ga_session_id + event_timestamp + event_name | 278,572 |
| seeds | fx_rates_daily | Dated FX quotes | Date × currency | rate_date + currency | 387 |
| _truth | orders_truth, summary.json | Generator ground truth | One order | order_id | 3,244 |

`_truth` is for testing only. It records the channel that really drove each order. It must never be joined into marts; dbt tests and the README use it to prove the warehouse recovers what the generator built in.

## Mess built in on purpose

| Problem | Where | What the warehouse has to do |
| --- | --- | --- |
| Platforms claim more orders than exist | Google claims any order with a Google click in 30 days and adds 8% modelled conversions; Meta claims 7-day clicks plus 14% of other orders as 1-day views. 300 web orders are claimed by both | Reconcile claimed vs Stripe-verified orders per channel and day |
| Duplicate export | Meta week of 12 Oct 2026 uploaded twice (`... (1).csv`) | De-duplicate on ad_id + day, keeping one file |
| Campaign rename | Google campaign 20481001 renamed on day 41 from `GS_Brand_UAE` to `Search \| Brand \| AE`; Google UTMs carry the campaign name | Join on campaign_id; SCD2 snapshot on campaign name |
| Paused campaign | Meta `RT_Cart_KSA` stops on day 60 | No rows after pause; don't zero-fill as spend |
| Three time zones | Google Ads in Asia/Dubai, Meta in America/Los_Angeles, Apple Search Ads and Stripe in UTC | Convert to UTC in staging, report on Dubai dates |
| Two account currencies | Google Ads in AED, Meta and Apple Search Ads in USD; KSA orders charged in USD | Convert with the dated FX seed |
| Header junk | Google Ads exports start with two title rows | Skip 2 rows before the header |
| Lost click ids | 14% of web orders with a tracked touch lose UTMs and click ids at checkout (1,177 of 1,774 web orders carry them); 10% of Google clicks have no gclid (iOS wbraid/gbraid) | The GA4 session history decides first; checkout metadata is the fallback; `match_method` records which, or unmatched |
| GA4 gaps | 8% of web purchases send no GA4 purchase event | Stripe stays the source of revenue truth |
| iOS attribution loss | 55% of iOS paid installs show as organic in AppsFlyer | Platform-reported installs exceed AppsFlyer-attributed ones |
| Refund timing | Refunds land 2 to 21 days after the charge; late-window refunds fall after the cutoff | Net revenue changes after the order date |

## Weekend

The generator lifts spend and traffic on `calendar.weekend_days` in `generator/config.yaml`, set to Friday and Saturday. Saudi Arabia still uses that weekend; the UAE moved to Saturday and Sunday in 2022. The simulation keeps Friday and Saturday for both markets. To follow the UAE rule, set `weekend_days: [Sat, Sun]`, regenerate, and set the dbt var `weekend_day_numbers` to `[6, 0]`.

GA4 sessions carry `page_referrer` on their landing events (search engine for organic search, `l.instagram.com` or `l.facebook.com` for social, the referring site for referrals, the ad platform for paid clicks). Direct and email visits send none.

## Column notes worth knowing

- `stripe.*.created` is Unix epoch seconds (UTC). `amount` is in minor units (fils or cents). `currency` is lower case, as Stripe returns it.
- `stripe.*.metadata` is a JSON string with `order_id`, `order_placed_at`, `platform`, and when captured `utm_source`, `utm_medium`, `utm_campaign`, `utm_content`, `gclid`, `fbclid`, `ga_client_id` (web) or `appsflyer_id` (app).
- `shop.orders` amounts ending `_aed` are in dirhams; `total_presentment` is what the customer was charged, in `currency`.
- `shop.customers` includes app users who registered but never ordered; buyers are customers with at least one order.
- GA4 `event_timestamp` is microseconds since epoch (UTC); `event_date` is the Dubai date. `collected_traffic_source` is set on session_start, page_view and first_visit. `fbclid` is only in the `page_location` query string, as in the real export.
- AppsFlyer times are UTC `YYYY-MM-DD HH:MM:SS`. `customer_user_id` is the shop customer_id, set once the user registers.
- Meta app campaigns report installs in `App installs`; Google app campaigns report installs in `Conversions`.

## Loading

| Target | How | Status |
| --- | --- | --- |
| DuckDB | `python validate/validate.py` reads the files directly | Run: 23 of 23 checks pass |
| Snowflake | `load/snowflake/01_setup.sql`, then `02_load_raw.sql` with Snowflake CLI | Run on a trial account, 7 December 2026: 359,828 rows, the same as DuckDB table by table |
| BigQuery | `python load/bigquery/load.py --project <id>` | Dry run passes; not yet run on a live project |
