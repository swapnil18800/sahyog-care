#!/bin/sh
set -eu
# Generated passwords are URL-safe alphanumeric strings, never caller SQL.
psql -v ON_ERROR_STOP=1 --username postgres --dbname postgres <<SQL
CREATE ROLE supabase_auth_admin LOGIN NOINHERIT PASSWORD '$AUTH_DB_PASSWORD';
CREATE SCHEMA auth AUTHORIZATION supabase_auth_admin;
ALTER ROLE supabase_auth_admin SET search_path = auth;
CREATE ROLE anon NOLOGIN;
CREATE ROLE authenticated NOLOGIN;
CREATE ROLE service_role NOLOGIN;
CREATE ROLE care_runtime LOGIN INHERIT PASSWORD '$CARE_DB_PASSWORD';
CREATE EXTENSION IF NOT EXISTS pgcrypto;
GRANT USAGE ON SCHEMA public TO supabase_auth_admin;
SQL
