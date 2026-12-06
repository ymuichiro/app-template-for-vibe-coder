#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
(cd backend && uv sync --locked)
pnpm --dir frontend install --frozen-lockfile
