#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp frontend/openapi.XXXXXX)
trap 'rm -f "$tmp"' EXIT
(cd backend && uv run --locked --no-sync python -m app.export_openapi) > "$tmp"
mv "$tmp" frontend/openapi.json
pnpm --dir frontend run generate-api
