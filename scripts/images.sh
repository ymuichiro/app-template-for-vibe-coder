#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${HARDENED_PYTHON_IMAGE:?Use reviewed upstream Python image@sha256:...}"
: "${BARE_PROXY_IMAGE:?Use reviewed upstream proxy image@sha256:...}"
for image in "$HARDENED_PYTHON_IMAGE" "$BARE_PROXY_IMAGE"; do
  [[ "$image" =~ @sha256:[0-9a-f]{64}$ ]] || { echo 'Base images must be pinned by digest' >&2; exit 1; }
done
read -r python_minor node_version uv_version pnpm_version < <(python - <<'PY'
import tomllib

with open('mise.toml', 'rb') as file:
    tools = tomllib.load(file)['tools']
print(tools['python'], tools['node'], tools['uv'], tools['pnpm'])
PY
)
args=(
  --platform linux/amd64
  --build-arg "HARDENED_PYTHON_IMAGE=$HARDENED_PYTHON_IMAGE"
  --build-arg "BARE_PROXY_IMAGE=$BARE_PROXY_IMAGE"
  --build-arg "PYTHON_MINOR=$python_minor"
  --build-arg "NODE_VERSION=$node_version"
  --build-arg "UV_VERSION=$uv_version"
  --build-arg "PNPM_VERSION=$pnpm_version"
)
for target in backend gateway; do
  tag="seedvarin-$target:local"
  docker build "${args[@]}" --target "$target" -t "$tag" .
  # Local image only; no registry image lookup. Mask secret findings.
  if ! trivy --config security/trivy.yaml image --image-src docker --skip-db-update --skip-java-db-update --skip-check-update --scanners secret --exit-code 1 --quiet "$tag" >/dev/null 2>&1; then
    echo 'Image secret scan failed or found a secret' >&2; exit 1
  fi
  trivy --config security/trivy.yaml image --image-src docker --skip-db-update --skip-java-db-update --skip-check-update --scanners vuln,misconfig --severity HIGH,CRITICAL --exit-code 1 "$tag"
done
for target in backend gateway; do
  docker tag "seedvarin-$target:local" "app-template-$target:local"
done
# Upstream launcher must still be in effect; no --entrypoint override.
docker run --rm --platform linux/amd64 --network none --cap-drop ALL --security-opt no-new-privileges --read-only seedvarin-backend:local /usr/bin/python3 --version
