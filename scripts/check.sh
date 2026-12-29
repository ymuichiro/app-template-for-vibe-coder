#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_OFFLINE=1
py() { (cd backend && uv run --locked --no-sync "$@"); }
frontend() { pnpm --dir frontend run "$@"; }
lint() { py ruff check .; py ruff format --check .; frontend lint; }
typecheck() { frontend typecheck:python; frontend typecheck; }
test_app() { py python -m pytest -q; frontend test; }
api_check() {
  git ls-files --error-unmatch frontend/openapi.json frontend/src/api.generated.ts >/dev/null
  bash scripts/generate-api.sh --check
}
vendor_check() {
  (
    cd frontend/src/vendor/notelligent-ui
    if command -v sha256sum >/dev/null; then
      sha256sum -c SHA256SUMS
    else
      shasum -a 256 -c SHA256SUMS
    fi
  )
}
case "${1:-all}" in
  lint) lint ;;
  typecheck) typecheck ;;
  test) test_app ;;
  all)
    test -f backend/uv.lock
    test -f frontend/pnpm-lock.yaml
    python scripts/check-tracked.py
    api_check
    vendor_check
    lint
    frontend typecheck:python
    test_app
    bash scripts/security.sh
    frontend build ;;
  *) echo 'Unknown check task' >&2; exit 2 ;;
esac
