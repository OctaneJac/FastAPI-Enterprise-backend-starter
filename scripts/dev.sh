#!/usr/bin/env bash
# Migrate the database, then build and run the API and Postgres.
# Extra arguments go to "up", e.g. ./scripts/dev.sh -d
set -euo pipefail

# Run from the project root, wherever the script is called from.
cd "$(dirname "${BASH_SOURCE[0]}")/.."

# compose.dev.yaml includes compose.db.yaml, so this covers both containers.
compose=(docker compose --env-file .env -f deployment/compose.dev.yaml)

# Starts Postgres, waits until it is healthy, then migrates in a throwaway app
# container. The image has no migrations in it, so mount them.
"${compose[@]}" run --rm --build \
  -v "$PWD/alembic.ini:/code/alembic.ini:ro" \
  -v "$PWD/migrations:/code/migrations:ro" \
  app alembic upgrade head

exec "${compose[@]}" up --build "$@"
