#!/usr/bin/env bash
# Build and run the API and Postgres. Extra arguments go to "up", e.g. ./scripts/dev.sh -d
set -euo pipefail

# Run from the project root, wherever the script is called from.
cd "$(dirname "${BASH_SOURCE[0]}")/.."

# compose.dev.yaml includes compose.db.yaml, so this starts both containers.
exec docker compose --env-file .env -f deployment/compose.dev.yaml up --build "$@"
