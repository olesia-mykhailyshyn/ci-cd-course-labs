#!/bin/sh
set -eu

docker-entrypoint.sh postgres &
pid=$!
trap 'kill -TERM "$pid"' TERM INT

export PGPASSWORD="$(cat /run/secrets/admin_password)"
until pg_isready -q -U postgres -h 127.0.0.1; do sleep 1; done

psql -v ON_ERROR_STOP=1 -U postgres -h 127.0.0.1 -d postgres -v app_pw="$(cat /run/secrets/app_password)" <<'SQL'
SELECT 'CREATE ROLE catshop LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'catshop')\gexec
ALTER ROLE catshop PASSWORD :'app_pw';
SELECT 'CREATE DATABASE catshop OWNER catshop' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'catshop')\gexec
SQL

wait "$pid"
