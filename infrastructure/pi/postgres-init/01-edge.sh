#!/bin/sh
# First start of the Pi's PostgreSQL volume: the edge store's database and its owner. The password comes from
# the environment and is passed as a psql variable (quoted by psql, never spliced into SQL).
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres -v edge_pw="$EDGE_DB_PASSWORD" <<'EOSQL'
CREATE ROLE edge LOGIN PASSWORD :'edge_pw';
CREATE DATABASE edge OWNER edge;
REVOKE ALL ON DATABASE edge FROM PUBLIC;
EOSQL
echo "01-edge.sh: database edge created"
