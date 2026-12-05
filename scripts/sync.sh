#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
test -f backend/uv.lock && test -f frontend/pnpm-lock.yaml || { echo 'Run mise run init and commit both locks first' >&2; exit 1; }
(cd backend && uv sync --locked)
pnpm --dir frontend install --frozen-lockfile
