#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
. ./scripts/isolated-compose.sh

compose config --quiet
compose up -d --build --wait --wait-timeout 90
compose ps
address=$(compose port frontend 3000)
home=$(curl -fsS --max-time 15 "http://$address/")
printf '%s' "$home" | grep -Fq '<title>DoubtMap</title>'
printf '%s' "$home" | grep -Fq 'href="/teacher/new"'
printf '%s' "$home" | grep -Fq 'href="/join"'
printf '%s\n' "DoubtMap landing page verified at http://$address/"
compose exec -T frontend node --input-type=module - < scripts/assert-smoke.mjs

revision=$(compose exec -T db sh -ec 'psql -XqAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT version_num FROM alembic_version"')
[ "$revision" = "0009_educational_analysis" ]
printf 'Migrated revision: %s\n' "$revision"

probe_id=$(compose exec -T backend python -c 'from uuid import uuid4; print(uuid4())')
before=$(compose exec -T backend python -m app.core.persistence_probe insert "$probe_id")

db_container=$(compose ps -q db)
compose stop db
unavailable=$(curl -sS --max-time 15 -w '\n%{http_code}' "http://$address/api/v1/health")
[ "$unavailable" = "$(printf '%s\n' '{"status":"unavailable","db":"unavailable"}' 503)" ]
printf '%s\n' "Proxied readiness returned HTTP 503 while PostgreSQL was stopped."

# Recreate all containers while keeping the named volume, including PostgreSQL.
compose up -d --no-build --force-recreate --wait --wait-timeout 90
[ "$db_container" != "$(compose ps -q db)" ]
compose exec -T frontend node --input-type=module - < scripts/assert-smoke.mjs
after=$(compose exec -T backend python -m app.core.persistence_probe read "$probe_id")
[ "$before" = "$after" ]
printf 'Persistence verified across container recreation: %s\n' "$after"
