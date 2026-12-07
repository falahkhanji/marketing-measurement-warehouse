# Case study: checking ad platform claims against Stripe

Wadi & Weft is a fictional Dubai retailer selling online to the UAE and Saudi Arabia through Google, Meta and Apple Search Ads. Its marketing team reads return on ad spend off each platform's dashboard, but each platform credits itself with any sale its ads touched, so together the dashboards report more ad-driven sales than the shop made.

I built a dbt warehouse to measure that gap. A Python generator writes 13 weeks of synthetic data in the shapes a real team receives: ad CSV exports, Stripe payments, AppsFlyer reports and the GA4 BigQuery export. It builds in the usual mess, including lost click ids, a renamed campaign, three time zones, two currencies and a duplicated export, and it keeps an answer key of which ad truly drove each order.

The warehouse gives identical results on DuckDB and a Snowflake trial account. It stages 16 sources and ties every order to one channel with a single rule: the last non-direct visit within 30 days, read from GA4 sessions, with checkout click ids as the fallback. Stripe stays the source of revenue. Ten marts carry enforced contracts, a MetricFlow layer defines 13 metrics, and 182 data tests plus 14 unit test cases run in CI on every pull request and push to main.

In the simulation, Google and Meta claim 1,760 web purchases against 1,138 verified, a ratio of 1.547. Meta's ROAS falls from 5.03 claimed to 2.70 verified, and Google's from 6.86 to 4.65. The warehouse puts 1,771 of 1,774 web orders on their true channel and campaign.

The ratio matches the generator partly by construction, because both use the same attribution rule. What it shows is narrower: the pipeline recovers a known rule from messy inputs. Whether that rule gives each channel fair credit is a question for an incrementality test.

All data is synthetic; every number describes the simulation.
