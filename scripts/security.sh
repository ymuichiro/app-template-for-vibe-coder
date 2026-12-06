#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
scan() {
  trivy --config security/trivy.yaml fs --skip-db-update --skip-java-db-update --skip-check-update "$@" .
}

# Secret findings are not printed (including matched code). Fail with a generic message.
if ! scan --scanners secret --exit-code 1 --quiet >/dev/null 2>&1; then
  echo 'Secret scan failed or found a secret; inspect locally in a protected terminal.' >&2; exit 1
fi
scan --scanners vuln,misconfig --severity HIGH,CRITICAL --exit-code 1
