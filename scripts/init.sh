#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Only initial setup or explicitly approved dependency updates.
(cd backend && uv lock && uv sync --locked)
pnpm --dir frontend install --no-frozen-lockfile
bash scripts/generate-api.sh
printf '%s\n' 'Review and commit backend/uv.lock, frontend/pnpm-lock.yaml, frontend/openapi.json, frontend/src/api.generated.ts.'
