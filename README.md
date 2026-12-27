# Marketing measurement warehouse

A dbt project that checks what ad platforms claim against the money Stripe actually collected, built for Wadi & Weft, a fictional Dubai retailer. Every row of data is synthetic and comes from a seeded generator in this repo, so the numbers below describe the simulation and not a real business.

![Animated overview: data flows from five sources through RAW, staging and intermediate models into the marts, then to the semantic layer, a dashboard and an AI agent; the platforms claim 1,760 web purchases against 1,138 verified, 1.547x](docs/images/warehouse-flow.svg)

## The problem

Google and Meta each count a sale as theirs when the buyer saw or clicked one of their ads, so the same order gets claimed by both and orders that no ad drove get claimed too. A team that adds up the platform dashboards ends up with more ad-driven sales than the business made, and sets budgets on returns that never happened. This warehouse puts every order through one attribution rule, ties it to Stripe revenue, and shows the gap by channel, campaign and day.

## Architecture

```mermaid
flowchart LR
    subgraph files["Synthetic source files (generator/)"]
        shop["Storefront orders, customers"]
        stripe["Stripe charges, refunds, disputes"]
        ads["Google Ads, Meta, Apple Search Ads exports"]
        af["AppsFlyer installs, in-app events"]
        ga4["GA4 BigQuery export"]
    end
    files --> load["Load to a raw database<br/>DuckDB locally or Snowflake"]
    load --> stg["Staging<br/>16 models"]
    seeds["Seeds<br/>channels, currencies, FX"] --> int
    stg --> int["Intermediate<br/>attribution, FX, net revenue, sessions"]
    int --> marts["Marts<br/>10 models with enforced contracts"]
    int --> snap["Snapshot<br/>campaign names, SCD2"]
    marts --> sl["MetricFlow semantic layer<br/>13 metrics"]
    marts --> exp["Exposures<br/>Streamlit dashboard, budget AI agent (planned)"]
    truth[("data/_truth<br/>answer key")] -.->|tests only| tests["Truth tests"]
    marts --> tests
```

The answer key in `data/_truth` never feeds a model. Only the file checks in `validate/`, the truth tests and one analysis read it.

## Lineage

![dbt lineage from 16 raw sources through staging, intermediate and marts to two exposures](docs/images/warehouse-dag.png)

The image is drawn from `target/manifest.json` by `scripts/render_dag.py` (`pip install -r requirements-docs.txt`, then `dbt parse && python scripts/render_dag.py`).

## What was simulated and why

Real marketing data can't be published, and it has no answer key: nobody knows which ad truly drove each order. A simulation can have both. `generator/generate.py` (seed 20261206) writes 13 weeks of trading, 1 September to 29 November 2026, for a shop selling apparel and homeware on the web and in iOS and Android apps, to the UAE and Saudi Arabia. That comes to 3,244 orders, 6,690 customers, 278,572 GA4 events and 353,089 raw rows. It also records the channel and campaign that really drove each order in `data/_truth`, so the warehouse can be graded.

The files have the shapes a real team gets: weekly CSV exports from the ads managers, Stripe objects with JSON metadata, an AppsFlyer report and the GA4 BigQuery export as newline-delimited JSON. They also carry the problems real data has, on purpose:

| Built-in problem | How the warehouse handles it |
| --- | --- |
| Google claims any order with a Google click in 30 days and adds 8% modelled conversions. Meta claims 7-day clicks plus 1-day views on 14% of other orders. 300 web orders are claimed by both. | One rule for every order, then a daily reconciliation of claims against verified orders (`fct_channel_reconciliation`) |
| 14% of web orders lose their UTMs and click ids at checkout, and 10% of Google clicks carry no gclid | The last non-direct GA4 session decides; checkout click ids and UTMs are the fallback when there's no GA4 visit to go on. `match_method` records which evidence was used |
| 8% of web purchases send no GA4 purchase event | Stripe stays the source of revenue; GA4 only supplies the visit history |
| 55% of paid iOS installs show as organic in AppsFlyer | Reported as AppsFlyer sees it, next to what the platforms claim |
| A Google campaign is renamed halfway through, and Google UTMs carry the name | Join on campaign id; keep the name history as SCD2 in `dim_campaign` and a snapshot |
| Google reports in Dubai time, Meta in Los Angeles time, Apple Search Ads and Stripe in UTC | Convert to UTC in staging, report on Dubai dates |
| Spend in AED and USD, Saudi orders charged in USD | Convert with a dated FX table |
| One Meta export uploaded twice, a paused campaign, two title rows above the Google header | De-duplicate on ad and day, don't zero-fill paused days, skip the junk rows |
| Refunds arrive 2 to 21 days after the charge | Revenue is net of refunds; disputes are flagged on the order |

`docs/data_dictionary.md` describes every raw file. `docs/marts_data_dictionary.md` describes every mart column and is generated from the contracts.

## Run it

You need Python 3.12 and no cloud account. In a fresh virtual environment (`python3.12 -m venv .venv && source .venv/bin/activate`):

```bash
pip install -r requirements.txt
python generator/generate.py
python load/duckdb/load_raw.py
dbt deps
dbt build
```

That generates the files in `data/`, lands them in `warehouse/raw.duckdb` and builds the models into `warehouse/analytics.duckdb`. With `pip install -r requirements-dev.txt` you can also run the ten business questions in `analyses/` (`python scripts/run_analyses.py`), query metrics (`mf query --metrics verified_roas,platform_roas --group-by channel`) and lint (`sqlfluff lint models tests analyses`).

## Tests

`dbt build` passes 220 of 220 checks and builds:

| What | Count |
| --- | --- |
| Data tests, including 3 custom and 2 that compare against the answer key | 182 |
| Unit tests (attribution rules and FX conversion) | 2, covering 14 cases |
| Models / seeds / snapshot | 32 / 3 / 1 |

Before dbt runs, `validate/validate.py` makes 23 checks on the generated files. GitHub Actions (`.github/workflows/dbt-ci.yml`) runs everything on every pull request and every push to main: generate, validate, load, check the data dictionary is current, lint, `dbt build`, validate the semantic layer, run the ten analyses, smoke-test the dashboard and build the docs.

## Result

Whole window, web orders, Google and Meta. Every figure is a property of the simulation.

| Channel | Web purchases the platform claims | Verified web orders | Claimed ÷ verified | Platform ROAS | Verified ROAS | CAC (AED) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Google Ads | 1,148 | 792 | 1.45 | 6.86 | 4.65 | 132 |
| Meta | 612 | 346 | 1.77 | 5.03 | 2.70 | 217 |
| Both | 1,760 | 1,138 | 1.547 | | | |

ROAS here is revenue over web campaign spend; verified ROAS uses Stripe net revenue. CAC is all of the channel's spend over the new customers it brought. Google's claims include its fractional modelled conversions.

The 1.547 matches the over-reporting the generator built in, and that match is partly by construction. The generator labels each order's true channel with the same rule the warehouse applies, last non-direct touch within 30 days. So the agreement shows the warehouse recovers that rule from messy inputs. It says nothing about whether last non-direct touch is the right way to give credit; that question needs an incrementality test.

Against the answer key, 1,771 of 1,774 web orders land on the true channel and campaign. The other 3 have no tags and no GA4 client id and stay unattributed. App orders do worse: 1,147 of 1,470 match. The other 323 are iOS orders whose paid install AppsFlyer recorded as organic. The warehouse reports what the attribution tool can see and doesn't try to model that loss.

## Further analyses

- [`analyses/attribution_comparison`](analyses/attribution_comparison): eight attribution models on the same verified orders.
- [`analyses/calibrated_mmm`](analyses/calibrated_mmm): a marketing mix model in Meridian and Robyn, calibrated with a geo test and graded against a known answer. It uses its own, longer simulation, and isn't part of CI.

## Dashboard

Code: [`dashboard/app.py`](dashboard/app.py). Click any screenshot to open it at full size.

<a href="docs/images/dashboard.png"><img src="docs/images/dashboard.png" width="100%" alt="Reconciliation tab: KPIs (AED 275k spend, AED 2.10M Stripe net revenue, over-reporting ratio 1.547, platform ROAS 6.08 vs verified 3.82, CAC AED 165), claimed vs verified web orders and ROAS for Google and Meta, cost per new customer, app installs and a by-channel table. Synthetic data."></a>

<a href="docs/images/dashboard-trend.png"><img src="docs/images/dashboard-trend.png" width="100%" alt="Trend tab: weekly over-reporting ratio for Google and Meta against the 1.0 line, weekly spend by channel and weekly verified ROAS. Synthetic data."></a>

<a href="docs/images/dashboard-audit.png"><img src="docs/images/dashboard-audit.png" width="100%" alt="Attribution audit tab: orders by channel, split by the match method that decided each one (gclid, fbclid, UTM, GA4 session, AppsFlyer install or unmatched). Synthetic data."></a>

`dashboard/app.py` is a Streamlit app on the marts. It has four tabs. Reconciliation shows claimed vs verified orders and ROAS by channel, cost per new customer, and app installs as the platforms and AppsFlyer count them. Trend shows the weekly over-reporting ratio, spend and verified ROAS. Campaigns has spend, claims and verified orders per campaign. Attribution audit counts the `match_method` behind every order's channel. Filters cover dates and channels. The metric definitions follow the semantic layer, and a smoke test in CI checks that the app renders and that its headline ratio equals the warehouse's.

```bash
pip install -r requirements-dashboard.txt
streamlit run dashboard/app.py
```

It reads `warehouse/analytics.duckdb` read-only (set `MMW_DUCKDB_PATH` to point elsewhere).

## Snowflake

The same project runs on Snowflake, and gives the same answers. On 7 December 2026 I ran it on a trial account (AWS us-east-2):

| Step | Result |
| --- | --- |
| `01_setup.sql` as ACCOUNTADMIN | Resource monitor capped at 20 credits a month, three XS warehouses that suspend after 60 seconds, RAW and ANALYTICS databases, LOADER, TRANSFORMER and REPORTER roles |
| `02_load_raw.sql` as LOADER | 359,828 raw rows in 16 tables, the same count as DuckDB table by table |
| `dbt build` as TRANSFORMER | 218 of 218 pass; the two answer-key tests run on DuckDB only |
| Marts compared with DuckDB | Same row count in all 10 marts, same totals by channel, campaign and match method, and an over-reporting ratio of 1.547 on both |
| The ten analyses | Same results on both engines, except question 6's answer-key column, which is DuckDB only |
| Cost | Under half a credit for the whole run, including three load attempts and three builds |

The run found one Snowflake-only bug that DuckDB couldn't: `COPY` with `match_by_column_name` skips column defaults, so `_loaded_at` landed empty for eight tables and `dbt source freshness` failed. The load now sets it from `metadata$start_scan_time`.

To run it on your own account, install `requirements-snowflake.txt` and the Snowflake CLI (`pipx install snowflake-cli`), copy `.env.example` to `.env` and fill it in. `.env` is gitignored and `scripts/sf.sh` reads it, so no credential goes into the repo. Then:

```bash
SNOWFLAKE_ROLE=ACCOUNTADMIN scripts/sf.sh snow sql -x -f load/snowflake/01_setup.sql
scripts/sf.sh snow sql -x -f load/snowflake/02_load_raw.sql
scripts/sf.sh dbt build
scripts/sf.sh snow sql -x -f load/snowflake/03_grant_reporter.sql
```

New Snowflake users get every granted role as a secondary role by default, so a session can quietly borrow privileges from ACCOUNTADMIN. I checked the role design with `use secondary roles none`: TRANSFORMER alone can read all 16 raw tables and owns every object dbt built, and REPORTER alone can read the marts but not RAW or the intermediate models.

## Other warehouses

Functions that differ between engines go through dispatched macros in `macros/cross_db/`, which have DuckDB and Snowflake versions. There are no BigQuery versions yet, so BigQuery would need its own JSON, epoch, date-parsing and time-zone code, and the `qualify` clauses would need checking. `load/bigquery/load.py` loads the files there but has only been dry-run.

## Repo map

| Path | Contents |
| --- | --- |
| `generator/`, `validate/` | Data generator, its config and the 23 file checks |
| `load/` | Loaders for DuckDB, Snowflake and BigQuery |
| `models/staging`, `models/intermediate`, `models/marts` | The dbt models, with tests and contracts in the YAML next to them |
| `models/marts/_semantic_layer.yml` | MetricFlow semantic models and metrics |
| `snapshots/`, `seeds/`, `tests/`, `macros/` | SCD2 snapshot, reference data, singular and truth tests, cross-database macros |
| `analyses/` | Ten business questions; results in `docs/analysis_results.md` |
| `dashboard/` | Streamlit dashboard on the marts, its SQL and a smoke test |
| `docs/` | Data dictionaries, analysis results, lineage image, case study |
