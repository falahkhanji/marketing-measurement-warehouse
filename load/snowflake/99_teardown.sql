-- Removes everything 01_setup.sql created. Irreversible: drops both databases.
use role accountadmin;
drop database if exists analytics;
drop database if exists raw;
drop warehouse if exists loading;
drop warehouse if exists transforming;
drop warehouse if exists reporting;
drop resource monitor if exists ww_monthly_cap;
drop role if exists reporter;
drop role if exists transformer;
drop role if exists loader;
