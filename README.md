# Marketing measurement warehouse: dataset

Synthetic data for Wadi & Weft, a fictional Dubai retailer that sells apparel and homeware on the web and in iOS and Android apps, to the UAE and Saudi Arabia. It runs Google Ads, Meta Ads and Apple Search Ads. Every row here comes from a seeded generator. Results built on it are properties of the simulation, not business findings.

The data mimics the files a real team would have: storefront orders and customers, Stripe payment objects, weekly ad-platform CSV exports, AppsFlyer install and in-app event reports, and the GA4 BigQuery export. dbt models it in Snowflake (primary), BigQuery and DuckDB.

## Run it

```bash
pip install numpy pyyaml duckdb
python generator/generate.py           # writes data/ (about 20 seconds, 23 MB)
python validate/validate.py            # 23 checks in DuckDB
```

Snowflake: run `load/snowflake/01_setup.sql`, then `snow sql -f load/snowflake/02_load_raw.sql` from this folder.
BigQuery: `python load/bigquery/load.py --project <gcp-project>` (works in the sandbox).

## Build the warehouse locally (DuckDB, no cloud account)

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python generator/generate.py           # SYNTHETIC source files in data/
python load/duckdb/load_raw.py         # lands them in warehouse/raw.duckdb, with _file, _line and _loaded_at
dbt deps && dbt build                  # models, snapshot, data and unit tests in warehouse/analytics.duckdb
```

Optional tools: `pip install -r requirements-dev.txt`, then `sqlfluff lint models tests analyses`, `pre-commit install`, and `mf query --metrics over_reporting_ratio,verified_roas,platform_roas --group-by channel` for the semantic layer metrics. `.github/workflows/dbt-ci.yml` runs the same steps on every pull request.

`profiles.yml` in this folder holds the DuckDB target and no secrets. The dbt sources point at a database called `raw`, which is the attached `warehouse/raw.duckdb` locally and the RAW database on Snowflake, so the same models run on both. The Snowflake versions of the cross-database macros in `macros/cross_db/` are written but haven't been run yet, and some intermediate models use `qualify`, `max_by` and `min_by`, which DuckDB and Snowflake support but BigQuery handles differently.

## What the simulation built in (seed 20261206)

These numbers come from `data/_truth/summary.json`. They describe the simulation, not any real business.

| | Value |
| --- | --- |
| Orders (web / app) | 3,244 (1,774 / 1,470) |
| Customers (incl. app registrants with no order) | 6,690 |
| App installs (paid, as simulated / attributed by AppsFlyer) | 11,977 (8,560 / 5,918) |
| Web orders truly driven by Google or Meta | 1,138 |
| Web orders Google claims, before its 8% modelled uplift | 1,063 |
| Web orders Meta claims | 612 |
| Claimed by both platforms | 300 |
| Platform-claimed web orders ÷ true paid web orders | 1.547 |
| Spend: Google Ads (AED) / Meta (USD) / Apple Search Ads (USD) | 135,898 / 32,272 / 5,659 |

`fct_channel_reconciliation` should reproduce the 1.547 over-reporting ratio within rounding.

See `docs/data_dictionary.md` for every table, its grain and keys, how the sources join, and the list of problems built in on purpose.
