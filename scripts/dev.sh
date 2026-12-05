#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Native host process can access the OS keyring. No insecure auth bypass.
pnpm --dir frontend run build
cd backend
exec uv run --locked --no-sync python -m app
