#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
. ./scripts/isolated-compose.sh

image=$(docker build --quiet --target test --file backend/Dockerfile .)
compose up -d --wait --wait-timeout 90 db
network=$(docker inspect --format '{{range $name, $value := .NetworkSettings.Networks}}{{$name}}{{end}}' "$(compose ps -q db)")
docker run --rm --network "$network" "$image" sh -ec   'alembic upgrade head && alembic check && pytest -p no:cacheprovider'
