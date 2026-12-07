-- Give the reporter role (BI tools, the AI agent) read access to the marts only.
-- Run after the first dbt build, as transformer, which owns the ANALYTICS database:
--   scripts/sf.sh snow sql -x -f load/snowflake/03_grant_reporter.sql
-- Safe to re-run.
use role transformer;
grant usage on schema analytics.marts to role reporter;
grant select on all tables in schema analytics.marts to role reporter;
grant select on all views in schema analytics.marts to role reporter;
grant select on future tables in schema analytics.marts to role reporter;
grant select on future views in schema analytics.marts to role reporter;
