#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python scripts/check-versions.py
# Runtime/base pins are intentionally supplied by the operator: no fabricated digests.
: "${HARDENED_PYTHON_IMAGE:?Use reviewed upstream Python image@sha256:...}"
: "${BARE_PROXY_IMAGE:?Use reviewed upstream proxy image@sha256:...}"
for image in "$HARDENED_PYTHON_IMAGE" "$BARE_PROXY_IMAGE"; do
  [[ "$image" =~ @sha256:[0-9a-f]{64}$ ]] || { echo 'Base images must be pinned by digest' >&2; exit 1; }
done
# One source for Python line, Node, uv and pnpm versions; Docker receives build args.
readarray_compat() { python - <<'PY'
import tomllib
with open('mise.toml','rb') as f:
    t=tomllib.load(f)['tools']
for name in ('python','node','uv','pnpm'):
    print(t[name])
PY
}
versions=$(readarray_compat)
python_minor=$(printf '%s\n' "$versions" | sed -n '1p')
node_version=$(printf '%s\n' "$versions" | sed -n '2p')
uv_version=$(printf '%s\n' "$versions" | sed -n '3p')
pnpm_version=$(printf '%s\n' "$versions" | sed -n '4p')
# Build only after lockfiles and generated API types exist; builds never receive secrets.
test -f backend/uv.lock && test -f frontend/pnpm-lock.yaml && test -f frontend/src/api.generated.ts
args=(--platform linux/amd64 --build-arg "HARDENED_PYTHON_IMAGE=$HARDENED_PYTHON_IMAGE" --build-arg "BARE_PROXY_IMAGE=$BARE_PROXY_IMAGE" --build-arg "PYTHON_MINOR=$python_minor" --build-arg "NODE_VERSION=$node_version" --build-arg "UV_VERSION=$uv_version" --build-arg "PNPM_VERSION=$pnpm_version")
for target in backend gateway; do
  tag="app-template-$target:local"
  docker build "${args[@]}" --target "$target" -t "$tag" .
  # Local image only; no registry image lookup. Mask secret findings.
  if ! trivy --config security/trivy.yaml image --image-src docker --skip-db-update --skip-java-db-update --skip-check-update --scanners secret --exit-code 1 --quiet "$tag" >/dev/null 2>&1; then
    echo 'Image secret scan failed or found a secret' >&2; exit 1
  fi
  trivy --config security/trivy.yaml image --image-src docker --skip-db-update --skip-java-db-update --skip-check-update --scanners vuln,misconfig --severity HIGH,CRITICAL --exit-code 1 "$tag"
done
# Upstream launcher must still be in effect; no --entrypoint override.
docker run --rm --platform linux/amd64 --network none --cap-drop ALL --security-opt no-new-privileges --read-only app-template-backend:local /usr/bin/python3 --version
