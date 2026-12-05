#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# No registry rules, SaaS, metrics, remote config or automatic dependency installation.
# For a strict guarantee, run this phase in an egress-denied runner after DB preparation.
export UV_OFFLINE=1 SEMGREP_SEND_METRICS=off SEMGREP_ENABLE_VERSION_CHECK=0
export TRIVY_DISABLE_TELEMETRY=true TRIVY_SKIP_VERSION_CHECK=true
(cd backend && uv run --locked --no-sync semgrep scan --metrics off --disable-version-check \
  --strict --error --config ../security/semgrep/rules.yaml --config ../security/semgrep/sql.yaml app sql ../frontend/src)
# Secret findings are not printed (including matched code). Fail with a generic message.
# Exit code 1 is used for any severity; do not silently ignore tool errors.
if ! trivy --config security/trivy.yaml fs --skip-db-update --skip-java-db-update --skip-check-update --scanners secret --exit-code 1 --quiet . >/dev/null 2>&1; then
  echo 'Secret scan failed or found a secret; inspect locally in a protected terminal.' >&2; exit 1
fi
trivy --config security/trivy.yaml fs --skip-db-update --skip-java-db-update --skip-check-update --scanners vuln,misconfig --severity HIGH,CRITICAL --exit-code 1 .
