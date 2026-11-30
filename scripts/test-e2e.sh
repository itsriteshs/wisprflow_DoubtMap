#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
. ./scripts/isolated-compose.sh

control=$(mktemp -d "${TMPDIR:-/tmp}/doubtmap-e2e.XXXXXX")
runner="$project-playwright"
finish() {
  docker stop "$runner" >/dev/null 2>&1 || true
  rm -f "$control/restart-requested" "$control/restart-complete" "$control/diagnostic-expected.json"
  rmdir "$control"
}
trap 'result=$?; finish || true; cleanup "$result"' EXIT

set --
if [ -n "${DOUBTMAP_SCREENSHOT_DIR:-}" ]; then
  mkdir -p "$DOUBTMAP_SCREENSHOT_DIR"
  screen_dir=$(cd "$DOUBTMAP_SCREENSHOT_DIR" && pwd)
  set -- --env DOUBTMAP_SCREENSHOTS=/screens --mount "type=bind,source=$screen_dir,target=/screens"
fi

image=$(docker build --quiet tests/e2e)
compose up -d --build --wait --wait-timeout 120
# Share the frontend network namespace so Chromium uses the real app on a secure
# localhost origin. The browser runner never receives the Docker socket.
frontend=$(compose ps -q frontend)
docker run --rm --init --ipc=host --name "$runner" --network "container:$frontend" \
  --mount "type=bind,source=$control,target=/control" "$@" "$image" npm test -- sessions.spec.mjs voice-keyless.spec.mjs teacher-intent.spec.mjs diagnostic.spec.mjs classroom-intelligence.spec.mjs feedback-loop.spec.mjs phase11.spec.mjs &
test_pid=$!

while [ ! -f "$control/restart-requested" ] && kill -0 "$test_pid" 2>/dev/null; do sleep 1; done
if [ -f "$control/restart-requested" ]; then
  compose restart backend
  compose up -d --wait --wait-timeout 90 --no-build
  touch "$control/restart-complete"
fi
wait "$test_pid"

compose exec -T backend python -c '
import json, sys
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.database import engine
from app.models.diagnostic import Assignment, Attempt, Diagnosis

with Session(engine) as db:
    for expected in json.load(sys.stdin):
        identifier = UUID(expected["assignment"])
        assignment = db.get(Assignment, identifier)
        diagnosis = db.get(Diagnosis, identifier)
        attempts = list(db.scalars(select(Attempt).where(Attempt.assignment_id == identifier)))
        assert assignment.status == "COMPLETE"
        assert diagnosis.outcome == expected["outcome"] and diagnosis.method == "RULE"
        assert (diagnosis.outcome == "INSUFFICIENT") == (not diagnosis.evidence_refs)
        assert len(attempts) == expected["turns"] and all(a.state == "COMMITTED" for a in attempts)
        print(f"Verified stored {diagnosis.outcome} with {len(attempts)} committed turns.")
' < "$control/diagnostic-expected.json"

# Real browser multipart and backend validation with a test-only provider adapter.
DOUBTMAP_TEST_INVITE=$(docker run --rm --network none "$image" node -e \
  'process.stdout.write(require("node:crypto").randomBytes(24).toString("hex"))')
export DOUBTMAP_TEST_INVITE
compose -f tests/e2e/voice-compose.yml up -d --build --wait --wait-timeout 120 backend
docker run --rm --init --ipc=host --name "$runner" --network "container:$frontend" \
  --env DOUBTMAP_TEST_INVITE "$@" "$image" npm test -- voice-fixture.spec.mjs teacher-intent.spec.mjs generated.spec.mjs
