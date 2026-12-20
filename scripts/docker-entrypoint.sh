#!/bin/sh
# Apply database migrations (and load the demo data on an empty database when asked) before
# starting the server. Runs once per container start, before the workers are forked.
set -eu
cd /app/backend
if [ "${SL_SEED_DEMO:-false}" = "true" ]; then
  python -m smartlogistics.manage init-db --seed-if-empty
else
  python -m smartlogistics.manage init-db
fi
exec "$@"
