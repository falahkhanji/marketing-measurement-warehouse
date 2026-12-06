# Analysis results

Output of `python scripts/run_analyses.py --markdown docs/analysis_results.md` on the DuckDB build.
The data is SYNTHETIC, so every number here is a property of the simulation, not a business finding.
The SQL is in `analyses/`; each file's header says how to read its result.

## 01 weekly_spend_vs_verified_revenue

Each week, what did we spend per paid channel, and how much Stripe-verified net revenue came back through that channel? Weeks start on Monday (dim_date.week_start_date).

| week_start_date | channel | spend_aed | verified_orders | verified_net_revenue_aed | verified_roas |
| --- | --- | --- | --- | --- | --- |
| 2026-08-31 | apple_search_ads | 1,286.70 | 1 | 729.75 | 0.57 |
| 2026-08-31 | google_ads | 9,250.77 | 68 | 43,264.63 | 4.68 |
| 2026-08-31 | meta_ads | 8,255.03 | 23 | 14,567.48 | 1.76 |
| 2026-09-07 | apple_search_ads | 1,581.63 | 5 | 2,302.49 | 1.46 |
| 2026-09-07 | google_ads | 10,381.03 | 78 | 47,978.17 | 4.62 |
| 2026-09-07 | meta_ads | 9,318.42 | 35 | 22,173.25 | 2.38 |
| 2026-09-14 | apple_search_ads | 1,670.75 | 4 | 1,943.30 | 1.16 |
| 2026-09-14 | google_ads | 10,420.15 | 69 | 41,760.72 | 4.01 |
| 2026-09-14 | meta_ads | 9,853.80 | 43 | 30,799.12 | 3.13 |
| 2026-09-21 | apple_search_ads | 1,661.14 | 6 | 4,347.72 | 2.62 |
| 2026-09-21 | google_ads | 10,431.05 | 91 | 55,788.35 | 5.35 |
| 2026-09-21 | meta_ads | 9,429.80 | 57 | 32,808.33 | 3.48 |
| 2026-09-28 | apple_search_ads | 1,654.76 | 9 | 6,176.99 | 3.73 |
| 2026-09-28 | google_ads | 10,931.69 | 79 | 57,582.19 | 5.27 |
| 2026-09-28 | meta_ads | 9,387.81 | 45 | 24,203.14 | 2.58 |
| 2026-10-05 | apple_search_ads | 1,475.48 | 14 | 9,309.31 | 6.31 |
| 2026-10-05 | google_ads | 10,322.40 | 83 | 58,285.22 | 5.65 |
| 2026-10-05 | meta_ads | 9,543.68 | 54 | 31,980.97 | 3.35 |
| 2026-10-12 | apple_search_ads | 1,625.77 | 8 | 4,465.47 | 2.75 |
| 2026-10-12 | google_ads | 10,586.55 | 84 | 50,516.06 | 4.77 |
| 2026-10-12 | meta_ads | 9,676.46 | 51 | 35,001.51 | 3.62 |
| 2026-10-19 | apple_search_ads | 1,739.57 | 15 | 7,615.90 | 4.38 |
| 2026-10-19 | google_ads | 10,187.62 | 77 | 45,338.09 | 4.45 |
| 2026-10-19 | meta_ads | 9,481.67 | 50 | 29,654.92 | 3.13 |
| 2026-10-26 | apple_search_ads | 1,578.43 | 13 | 7,459.05 | 4.73 |
| 2026-10-26 | google_ads | 10,563.87 | 100 | 71,554.68 | 6.77 |
| 2026-10-26 | meta_ads | 9,852.33 | 47 | 30,100.52 | 3.06 |
| 2026-11-02 | apple_search_ads | 1,772.35 | 12 | 8,756.75 | 4.94 |
| 2026-11-02 | google_ads | 10,724.88 | 78 | 49,661.52 | 4.63 |
| 2026-11-02 | meta_ads | 8,579.08 | 51 | 37,683.46 | 4.39 |
| 2026-11-09 | apple_search_ads | 1,543.93 | 20 | 15,760.59 | 10.21 |
| 2026-11-09 | google_ads | 10,937.48 | 110 | 65,542.63 | 5.99 |
| 2026-11-09 | meta_ads | 8,352.39 | 53 | 38,839.58 | 4.65 |
| 2026-11-16 | apple_search_ads | 1,575.95 | 12 | 9,855.19 | 6.25 |
| 2026-11-16 | google_ads | 10,375.22 | 80 | 51,305.68 | 4.95 |
| 2026-11-16 | meta_ads | 8,112.31 | 40 | 24,353.44 | 3.00 |
| 2026-11-23 | apple_search_ads | 1,616.77 | 14 | 7,496.95 | 4.64 |
| 2026-11-23 | google_ads | 10,785.64 | 110 | 74,330.15 | 6.89 |
| 2026-11-23 | meta_ads | 8,675.19 | 63 | 40,654.99 | 4.69 |

## 02 over_reporting_by_platform

How many more web purchases do Google and Meta claim than Stripe verifies for them? Whole window. The last row (channel null) is both platforms together.

| channel | claimed_purchases | verified_orders | over_reporting_ratio | claimed_revenue_aed | verified_net_revenue_aed |
| --- | --- | --- | --- | --- | --- |
| google_ads | 1,148.04 | 792 | 1.450 | 738,953.26 | 501,207.35 |
| meta_ads | 612.00 | 346 | 1.769 | 406,139.80 | 218,289.61 |
|  | 1,760.04 | 1,138 | 1.547 | 1,145,093.06 | 719,496.96 |

## 03 cac_by_acquisition_cohort

What did a new customer cost, by the month of their first order and the channel that brought them, and how much net revenue has each cohort returned so far?

| cohort_month | channel | new_customers | spend_aed | cac_aed | cohort_net_revenue_aed | net_revenue_per_customer_aed |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-09-01 | apple_search_ads | 21 | 6,831.49 | 325 | 29,187.84 | 1,390 |
| 2026-09-01 | google_ads | 329 | 45,105.83 | 137 | 224,638.91 | 683 |
| 2026-09-01 | meta_ads | 172 | 40,720.84 | 237 | 130,594.31 | 759 |
| 2026-10-01 | apple_search_ads | 36 | 7,269.65 | 202 | 23,546.93 | 654 |
| 2026-10-01 | google_ads | 351 | 46,516.51 | 133 | 257,100.43 | 732 |
| 2026-10-01 | meta_ads | 198 | 42,657.08 | 215 | 140,804.62 | 711 |
| 2026-11-01 | apple_search_ads | 39 | 6,682.09 | 171 | 33,484.69 | 859 |
| 2026-11-01 | google_ads | 347 | 44,276.01 | 128 | 234,941.43 | 677 |
| 2026-11-01 | meta_ads | 175 | 35,140.05 | 201 | 123,525.64 | 706 |

## 04 unmatched_orders_by_reason

How did each order get tied to a channel, and why could some not be tied at all?

| order_platform | match_method | unmatched_reason | orders | pct_of_platform_orders | net_revenue_aed |
| --- | --- | --- | --- | --- | --- |
| android | appsflyer_id | - | 640 | 100.0 | 428,041.51 |
| ios | appsflyer_id | - | 830 | 100.0 | 538,302.07 |
| web | ga_client_id | - | 619 | 34.9 | 406,138.66 |
| web | gclid | - | 613 | 34.6 | 394,622.04 |
| web | fbclid | - | 293 | 16.5 | 184,265.91 |
| web | utm | - | 246 | 13.9 | 151,232.84 |
| web | unmatched | no_tags_and_no_ga_client_id | 3 | 0.2 | 1,804.49 |

## 05 roas_by_campaign

For each web campaign, what return on ad spend does the platform report, and what does Stripe-verified net revenue say?

| platform | campaign_id | campaign_name | spend_aed | claimed_purchases | verified_orders | platform_roas | verified_roas |
| --- | --- | --- | --- | --- | --- | --- | --- |
| google_ads | 20481001 | Search \| Brand \| AE | 17,447.78 | 532.44 | 404 | 19.18 | 14.21 |
| meta_ads | 120210000000101 | ASC_Shopping_UAE_KSA | 58,787.43 | 354.00 | 125 | 4.06 | 1.30 |
| google_ads | 20481003 | PMax_Shopping_All | 50,502.77 | 393.12 | 249 | 5.19 | 3.35 |
| google_ads | 20481002 | GS_Generic_Apparel_UAE_KSA | 39,810.93 | 222.48 | 139 | 3.58 | 2.11 |
| meta_ads | 120210000000103 | RT_Cart_KSA | 6,734.87 | 69.00 | 59 | 7.20 | 5.85 |
| meta_ads | 120210000000102 | RT_Cart_UAE | 15,184.40 | 189.00 | 162 | 7.84 | 6.73 |

## 06 app_installs_three_views

How many app installs does each ad platform report, and how many does AppsFlyer attribute to it? The last row (channel null) adds the simulation's count of truly paid installs.

| channel | platform_reported_installs | appsflyer_attributed_installs | paid_installs_in_simulation |
| --- | --- | --- | --- |
| apple_search_ads | 2,424.00 | 1,063 |  |
| google_ads | 3,810.40 | 2,785 |  |
| meta_ads | 3,382.00 | 2,070 |  |
| organic_app | 0.00 | 6,059 |  |
|  | 9,616.40 | 5,918 | 8,560 |

## 07 refund_impact_on_roas

How much do refunds pull down each paid channel's verified ROAS?

| channel | orders | refunded_orders | spend_aed | gross_revenue_aed | net_revenue_aed | pct_revenue_lost | gross_roas | net_roas |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| apple_search_ads | 133 | 3 | 20,783.23 | 88,274.90 | 86,219.46 | 2.3 | 4.25 | 4.15 |
| google_ads | 1,107 | 35 | 135,898.35 | 731,458.71 | 712,908.09 | 2.5 | 5.38 | 5.25 |
| meta_ads | 612 | 21 | 118,517.97 | 401,289.05 | 392,820.71 | 2.1 | 3.39 | 3.31 |

## 08 new_vs_returning_revenue

Per channel, how much verified net revenue comes from first orders and how much from customers coming back?

| channel | first_orders | returning_orders | first_order_net_revenue_aed | returning_net_revenue_aed | pct_revenue_returning |
| --- | --- | --- | --- | --- | --- |
| google_ads | 1,027 | 80 | 662,861.44 | 50,046.65 | 7.0 |
| organic_app | 582 | 174 | 380,489.75 | 113,402.53 | 23.0 |
| meta_ads | 545 | 67 | 345,679.18 | 47,141.53 | 12.0 |
| organic_search | 254 | 3 | 173,996.09 | 3,539.18 | 2.0 |
| email | 186 | 22 | 116,748.27 | 13,641.44 | 10.5 |
| apple_search_ads | 96 | 37 | 60,939.10 | 25,280.36 | 29.3 |
| direct | 94 | 1 | 64,984.74 | 736.00 | 1.1 |
| organic_social | 36 | 3 | 21,132.01 | 2,610.52 | 11.0 |
| referral | 34 | 0 | 19,374.24 | 0.00 | 0.0 |
| unattributed | 3 | 0 | 1,804.49 | 0.00 | 0.0 |

## 09 google_campaign_rename_impact

Google campaign 20481001 was renamed from GS_Brand_UAE to "Search | Brand | AE" partway through the window, and Google UTMs carry the campaign name. How many of its orders would a report lose if it joined orders to campaigns on name instead of id?

| orders_on_campaign | orders_via_gclid_without_utm | orders_tagged_old_name | orders_tagged_new_name | join_on_current_name | join_on_name_valid_on_order_date | join_on_any_name |
| --- | --- | --- | --- | --- | --- | --- |
| 404 | 56 | 171 | 177 | 177 | 348 | 348 |

## 10 meta_timezone_shift

Meta's ad account reports on Los Angeles dates, and the business reports on Dubai dates, 11 to 12 hours ahead. How much does that shift move Meta's verified orders between days, and how much closer do Meta's daily claims sit to verified orders counted on Meta's own clock?

| meta_web_orders | orders_on_a_different_date | days_compared | mean_daily_gap_dubai_dates | mean_daily_gap_los_angeles_dates | correlation_dubai_dates | correlation_los_angeles_dates |
| --- | --- | --- | --- | --- | --- | --- |
| 346 | 86 | 90 | 3.39 | 3.09 | 0.441 | 0.592 |
