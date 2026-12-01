#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Standalone synthetic stack: no host socket, real data, or volume cleanup.
project="${COMPOSE_PROJECT_NAME:-evios-rbac-local-test}"
compose=(docker compose -p "$project" -f compose.local.yml)
"${compose[@]}" build backend
"${compose[@]}" up -d --wait db
"${compose[@]}" run --rm -T backend sh -c 'python -m app.test_database && alembic upgrade head'
"${compose[@]}" run --rm -T backend pytest tests/ -q -p no:cacheprovider "$@"
