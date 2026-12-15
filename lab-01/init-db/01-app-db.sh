#!/bin/sh
set -eu

psql -v ON_ERROR_STOP=1 --username postgres --dbname postgres -v app_pw="$APP_DB_PASSWORD" <<'SQL'
CREATE ROLE catshop LOGIN PASSWORD :'app_pw';
CREATE DATABASE catshop OWNER catshop;
SQL

psql -v ON_ERROR_STOP=1 --username catshop --dbname catshop <<'SQL'
CREATE TABLE IF NOT EXISTS visits (
  id serial PRIMARY KEY,
  at timestamptz DEFAULT now()
);
SQL
