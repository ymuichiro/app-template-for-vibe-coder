#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
(cd backend && uv lock && uv sync --locked)
pnpm --dir frontend install --no-frozen-lockfile
printf '%s\n' 'Review and commit backend/uv.lock and frontend/pnpm-lock.yaml.'
