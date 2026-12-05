#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_OFFLINE=1
py() { (cd backend && uv run --locked --no-sync "$@"); }
frontend() { pnpm --dir frontend run "$@"; }
lint() { py ruff check .; py ruff format --check .; frontend lint; py sqlfluff lint sql; }
typecheck() { frontend typecheck:python; frontend typecheck; }
test_app() { py python -m pytest -q; frontend test; }
api_check() {
  git ls-files --error-unmatch frontend/openapi.json frontend/src/api.generated.ts >/dev/null
  # Refuse dirty generated files, then regenerate and check for drift.
  git diff --exit-code -- frontend/openapi.json frontend/src/api.generated.ts
  git diff --cached --exit-code -- frontend/openapi.json frontend/src/api.generated.ts
  bash scripts/generate-api.sh
  git diff --exit-code HEAD -- frontend/openapi.json frontend/src/api.generated.ts
}
case "${1:-all}" in
  lint) lint ;;
  typecheck) typecheck ;;
  test) test_app ;;
  all)
    test -f backend/uv.lock && test -f frontend/pnpm-lock.yaml
    python scripts/check-tracked.py; python scripts/check-versions.py; api_check; lint; typecheck; test_app; bash scripts/security.sh; frontend build ;;
  *) echo 'Unknown check task' >&2; exit 2 ;;
esac
