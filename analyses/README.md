# Analyses

Ten questions a marketing manager would ask of this warehouse, written as dbt analyses so they use `ref()` and the cross-database macros. They read the marts, plus the intermediate attribution model in question 9 and the simulation's answer key (`data/_truth/summary.json`) in question 6. The data is SYNTHETIC, so every answer is a property of the simulation.

| File | Question |
| --- | --- |
| `01_weekly_spend_vs_verified_revenue.sql` | Weekly spend and Stripe-verified net revenue per paid channel |
| `02_over_reporting_by_platform.sql` | Web purchases Google and Meta claim vs what Stripe verifies |
| `03_cac_by_acquisition_cohort.sql` | Cost per new customer by first-order month and channel, with cohort revenue so far |
| `04_unmatched_orders_by_reason.sql` | How each order was tied to a channel, and why some couldn't be |
| `05_roas_by_campaign.sql` | Platform-reported vs verified ROAS for each web campaign |
| `06_app_installs_three_views.sql` | App installs as the platforms report them, as AppsFlyer attributes them, and the simulation's paid total |
| `07_refund_impact_on_roas.sql` | How much refunds reduce each paid channel's ROAS |
| `08_new_vs_returning_revenue.sql` | First-order vs returning-customer revenue per channel |
| `09_google_campaign_rename_impact.sql` | Orders a name-based campaign join would lose after the Google rename |
| `10_meta_timezone_shift.sql` | How Meta's Los Angeles account dates shift daily numbers against Dubai dates |

Run them all after `dbt build`:

```bash
python scripts/run_analyses.py --markdown docs/analysis_results.md
```

The script compiles the analyses with dbt, runs each compiled query on `warehouse/analytics.duckdb` and fails if any query errors or returns nothing. CI runs it on every pull request and every push to main. The latest output is in [`docs/analysis_results.md`](../docs/analysis_results.md).

Two numbers can look inconsistent until you see what each includes. Questions 1, 3 and 7 count all of a channel's spend and all its orders, web and app together. Question 2, question 5 and the `verified_roas` metric in the semantic layer use web campaigns and web orders only, so Meta's ROAS is lower there.

## Running on Snowflake or BigQuery

Dates go through `dbt.date_trunc` and the project's `to_business_date` macro. Both compile for DuckDB and Snowflake; `to_business_date` has no BigQuery version yet. The rest is standard SQL with these exceptions:

| Construct | Used in | Snowflake | BigQuery |
| --- | --- | --- | --- |
| `read_json_auto()` on `data/_truth` | 06 | Not called: the truth column is null | Not called: the truth column is null |
| `group by rollup (...)` | 02 | Supported | Supported |
| `order by ... nulls last` | 02, 06 | Supported | Supported |
| `to_business_date` macro | 10 | Supported | Needs a `bigquery__` version, for example `date(ts, 'America/Los_Angeles')` |
| `corr()` | 10 | Supported | Supported |
| Scalar subqueries in the select list | 06, 10 | Supported | Supported |

On 7 December 2026 all ten ran on a Snowflake trial account and returned the same results as on DuckDB, apart from question 6's answer-key column. None has been run on BigQuery.
