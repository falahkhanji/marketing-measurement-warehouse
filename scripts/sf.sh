#!/usr/bin/env bash
# Run a command with the Snowflake settings from .env and DBT_TARGET=snowflake.
#   scripts/sf.sh dbt build
#   scripts/sf.sh snow sql -x -f load/snowflake/02_load_raw.sql
# Values are exported literally (no shell expansion), so passwords with $ or quotes are safe.
# A variable already set in the environment wins over .env, e.g. for the one-off setup script:
#   SNOWFLAKE_ROLE=ACCOUNTADMIN scripts/sf.sh snow sql -x -f load/snowflake/01_setup.sql
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { echo ".env not found: copy .env.example to .env and fill it in" >&2; exit 1; }
while IFS= read -r line || [ -n "$line" ]; do
  case "$line" in ''|'#'*) continue ;; esac
  key="${line%%=*}"
  [ -n "${!key+x}" ] || export "$key=${line#*=}"
done < .env
export DBT_TARGET="${DBT_TARGET:-snowflake}"
exec "$@"
