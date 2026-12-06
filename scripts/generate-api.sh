#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-}" in
  --check|"") ;;
  *) echo 'Usage: generate-api.sh [--check]' >&2; exit 2 ;;
esac

tmp=$(mktemp -d "$PWD/frontend/.openapi.XXXXXX")
trap 'rm -f "$tmp/openapi.json" "$tmp/api.generated.ts"; rmdir "$tmp"' EXIT
(cd backend && uv run --locked --no-sync python -m app.export_openapi) > "$tmp/openapi.json"
pnpm --dir frontend exec openapi-typescript "$tmp/openapi.json" -o "$tmp/api.generated.ts"

if [[ "${1:-}" == --check ]]; then
  diff -u frontend/openapi.json "$tmp/openapi.json"
  diff -u frontend/src/api.generated.ts "$tmp/api.generated.ts"
else
  mv "$tmp/openapi.json" frontend/openapi.json
  mv "$tmp/api.generated.ts" frontend/src/api.generated.ts
fi
