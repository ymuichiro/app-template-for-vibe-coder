# Set base image refs through scripts/images.sh. No mise in containers.
ARG HARDENED_PYTHON_IMAGE=ghcr.io/ymuichiro/secure-runtime-base-images-for-azure-app-service-python:latest
ARG BARE_PROXY_IMAGE=bare-app-proxy:0.1.0
ARG NODE_VERSION=24.23.0
ARG UV_VERSION=0.13.10
FROM ghcr.io/astral-sh/uv:${UV_VERSION}@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv-bin
FROM ${HARDENED_PYTHON_IMAGE} AS python-build
USER 0:0
ARG PYTHON_MINOR=3.13
ARG UV_VERSION
WORKDIR /build
COPY --from=uv-bin /uv /usr/local/bin/uv
# Check the actual runtime, not only image metadata. Never download another Python.
RUN test "$(/usr/bin/python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')" = "$PYTHON_MINOR" \
    && test "$(uv --version | cut -d' ' -f2)" = "$UV_VERSION"
ENV UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --python /usr/bin/python3 --no-cache

FROM ${HARDENED_PYTHON_IMAGE} AS backend
USER 0:0
WORKDIR /app
COPY --from=python-build --chown=0:0 /opt/venv /opt/venv
COPY --chown=0:0 backend/app/ /app/app/
RUN chmod -R a-w /app /opt/venv
USER 10001:10001
# Keep inherited hardened ENTRYPOINT; pass an absolute glibc executable.
EXPOSE 8000
CMD ["/opt/venv/bin/python", "-m", "uvicorn", "app.main:app", "--app-dir", "/app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-proxy-headers"]

FROM node:${NODE_VERSION}-bookworm-slim@sha256:f3690d9da7fcdea20facb2f14f08cbd0f6e442164d8b4bae44f11e850597b48f AS frontend-build
ARG NODE_VERSION
ARG PNPM_VERSION=10.11.0
WORKDIR /build
RUN test "$(node --version)" = "v${NODE_VERSION}" \
    && npm install --global --ignore-scripts "pnpm@${PNPM_VERSION}" \
    && test "$(pnpm --version)" = "$PNPM_VERSION"
COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
COPY frontend/src/ ./src/
RUN pnpm run build

FROM ${BARE_PROXY_IMAGE} AS proxy-dist

FROM public.ecr.aws/amazonlinux/amazonlinux@sha256:a94c1bf58d6b2bfea28d95c1e472431fb492ab3267d91ff0a79100c68f888fbc AS gateway
USER 0:0
# Use signed packages from the same Amazon Linux 2023 repository snapshot.
RUN microdnf --releasever=2023.12.20261204 --setopt=install_weak_deps=0 -y update \
    && microdnf --releasever=2023.12.20261204 --setopt=install_weak_deps=0 -y install \
        openssl-libs-3.5.8-1.amzn2023.0.5 \
        zlib-1.2.11-33.amzn2023.0.6 \
        libzstd-1.5.7-2.amzn2023.0.1 \
        ca-certificates \
    && microdnf clean all \
    && printf 'bareapp:x:10001:\n' >> /etc/group \
    && printf 'bareapp:x:10001:10001::/nonexistent:/sbin/nologin\n' >> /etc/passwd
WORKDIR /app
COPY --from=proxy-dist --chown=0:0 /usr/local/bin/bare-app-proxy /usr/local/bin/bare-app-proxy
COPY --from=proxy-dist --chown=0:0 /app/build/ /app/build/
COPY --from=proxy-dist --chown=0:0 /app/public/ /app/public/
COPY --from=frontend-build --chown=0:0 /build/dist/ /app/template-public/
COPY --chown=0:0 proxy/production.toml /app/template-config.toml
RUN chmod -R a-w /app/template-public /app/template-config.toml
USER 10001:10001
# Keep upstream proxy ENTRYPOINT. Config mounted read-only with actual origin.
EXPOSE 8080 9443
STOPSIGNAL SIGTERM
ENTRYPOINT ["bare-app-proxy"]
CMD ["--config", "/app/template-config.toml"]
