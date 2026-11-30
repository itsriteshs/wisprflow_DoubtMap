#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
image=$(docker build --quiet --target source frontend)
docker run --rm --network none "$image" sh -ec   'npm run lint && npm run typecheck && npm test && npm run build'
