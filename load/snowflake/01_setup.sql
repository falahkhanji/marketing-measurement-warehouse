-- Wadi & Weft (FICTIONAL) marketing warehouse: Snowflake account setup.
-- Run once as ACCOUNTADMIN on a trial account. Creates two databases, three
-- XS warehouses that suspend after 60s, three least-privilege roles and a
-- resource monitor that suspends everything at the credit cap.

use role accountadmin;

-- 1. Cost guard first --------------------------------------------------------
create or replace resource monitor ww_monthly_cap
  with credit_quota = 20
  frequency = monthly
  start_timestamp = immediately
  triggers
    on 50 percent do notify
    on 80 percent do notify
    on 100 percent do suspend
    on 110 percent do suspend_immediate;

-- 2. Warehouses -------------------------------------------------------------
create warehouse if not exists loading
  warehouse_size = xsmall auto_suspend = 60 auto_resume = true initially_suspended = true
  comment = 'Fivetran and file loads';
create warehouse if not exists transforming
  warehouse_size = xsmall auto_suspend = 60 auto_resume = true initially_suspended = true
  comment = 'dbt runs';
create warehouse if not exists reporting
  warehouse_size = xsmall auto_suspend = 60 auto_resume = true initially_suspended = true
  comment = 'BI tools and the AI agent';
-- warehouses that already existed keep their settings above, so set the cost guards explicitly
alter warehouse loading      set auto_suspend = 60 auto_resume = true;
alter warehouse transforming set auto_suspend = 60 auto_resume = true;
alter warehouse reporting    set auto_suspend = 60 auto_resume = true;
alter warehouse loading      set resource_monitor = ww_monthly_cap;
alter warehouse transforming set resource_monitor = ww_monthly_cap;
alter warehouse reporting    set resource_monitor = ww_monthly_cap;

-- 3. Databases --------------------------------------------------------------
create database if not exists raw comment = 'Landed source data, SYNTHETIC (Wadi & Weft is fictional)';
create database if not exists analytics comment = 'dbt models built from RAW';

-- 4. Roles ------------------------------------------------------------------
create role if not exists loader;
create role if not exists transformer;
create role if not exists reporter;
grant role loader to role sysadmin;
grant role transformer to role sysadmin;
grant role reporter to role sysadmin;

-- loader: writes RAW only
grant usage on warehouse loading to role loader;
grant ownership on database raw to role loader copy current grants;
-- schemas that existed before (for example from a course project) stay with their owner;
-- loader only needs to create tables in them
grant usage, create table on all schemas in database raw to role loader;

-- transformer: reads RAW, owns ANALYTICS
grant usage on warehouse transforming to role transformer;
grant usage on database raw to role transformer;
grant usage on all schemas in database raw to role transformer;
grant usage on future schemas in database raw to role transformer;
grant select on all tables in database raw to role transformer;
grant select on future tables in database raw to role transformer;
grant ownership on database analytics to role transformer copy current grants;

-- reporter: reads marts only. dbt creates the marts schema, so the schema and table grants
-- are in 03_grant_reporter.sql, run after the first dbt build.
grant usage on warehouse reporting to role reporter;
grant usage on database analytics to role reporter;

-- 5. Users ------------------------------------------------------------------
-- The person running this script gets the loader and transformer roles, which is enough to run
-- 02_load_raw.sql and dbt. For an unattended job, create a service user with a key pair instead
-- (never commit a password or private key):
--   create user dbt_service type = service default_role = transformer default_warehouse = transforming
--     rsa_public_key = '<public key>';
--   grant role transformer to user dbt_service;
set setup_user = current_user();
grant role loader to user identifier($setup_user);
grant role transformer to user identifier($setup_user);
grant role reporter to user identifier($setup_user);
