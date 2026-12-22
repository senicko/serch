#!/usr/bin/env bash
# Apply new migrations to the development database, then save its structure to db/schema.sql.
set -euo pipefail
cd "$(dirname "$0")/.."

export DATABASE_URL="${DATABASE_URL:-postgresql://serch:serch@127.0.0.1:5432/serch?sslmode=disable}"

dbmate --no-dump-schema --wait up

# Use pg_dump from the container so its version always matches the server.
# The \restrict lines contain a random key, so remove them to keep diffs clean.
schema="$(docker compose exec -T postgres \
    pg_dump --username serch --schema-only --no-owner --no-privileges serch)"
grep -vE '^\\(un)?restrict ' <<<"$schema" >db/schema.sql
