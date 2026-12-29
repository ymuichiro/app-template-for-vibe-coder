<h1 align="center">Seedvarin · App Template for Vibe Coding</h1>

<p align="center"><strong>Keep your AI coding agent focused on the UI and business logic.</strong></p>
<p align="center">A FastAPI and Vite starter with OIDC, sessions and optional file transfers through Bare App Proxy.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license"></a>
  <a href="https://github.com/ymuichiro/app-template-for-vibe-coder/stargazers"><img src="https://img.shields.io/github/stars/ymuichiro/app-template-for-vibe-coder" alt="GitHub stars"></a>
</p>

<p align="center">
  <a href="#quickstart">Quickstart</a> ·
  <a href="#azure-reference-architecture">Azure architecture</a> ·
  <a href="#quality-checks">Quality checks</a> ·
  <a href="README.ja.md">Japanese</a>
</p>

## Why use this template?

Bare App Proxy handles OIDC sign-in, sessions and static asset delivery, so you and your coding agent can focus on screens, workflows and business rules. FastAPI receives a verified user ID over a private API connection. Your application uses that identity to decide which resources a user can access. The Vite frontend uses TypeScript types generated from the API's OpenAPI contract.

When your app needs uploads or downloads, you can configure the Proxy to carry file bytes to Azure Blob Storage or Amazon S3. Your app owns file records and access decisions through the integration hooks. The starter enables sign-in and API routing. File transfer is an optional integration. [Bare App Proxy integration guide](https://github.com/ymuichiro/bare-app-proxy/blob/f5c387db5611ef875c839106519dd291a9f63aca/docs/INTEGRATION.md)

If you are deploying prebuilt OCI images, refer to the [distribution instructions](docs/RELEASE.md) included in the runtime archive.

## Quickstart

Use Git, Bash and **mise 2026.12.3 or later** on macOS or Linux. Run these commands from the repository root.

```bash
mise trust
mise install
mise run sync
mise run setup -- quickstart
mise run dev
```

Quickstart uses defaults and prompts only for missing required values. Run `mise run setup` for the menu, or use `mise run setup -- status`, `mise run setup -- all` or `mise run setup -- group basic`.

Local edits to general settings go in Git-ignored `.local/settings.json`. Environment variables take precedence. Secret input is hidden and saved under `<APP_ID>.dev` in macOS Keychain, Linux Secret Service or KWallet. If Keyring selects multiple backends, set the same `PYTHON_KEYRING_BACKEND` for setup and startup.

Define fields in [Settings or Secrets](backend/app/settings.py). Use `description` for help and `json_schema_extra` for `group` and `quickstart`. Fields without defaults are required.

### Upgrade from Application Template

Keep the existing `APP_ID`, `APP_ENV`, Keyring or Key Vault, Redis, public origin and OIDC configuration. The default Keyring service is `com.example.app-template.dev`. To retain existing browser sessions, keep the Redis key prefix and session signing, refresh encryption and CSRF keys. Existing secrets and callback registrations can be reused.

### Sign in through the Proxy

1. Build Bare App Proxy from commit `f5c387d` and provide Redis and an HTTPS OIDC provider. Register `https://localhost:9443/auth/callback` for your confidential client. [Pinned build instructions](https://github.com/ymuichiro/bare-app-proxy/blob/f5c387db5611ef875c839106519dd291a9f63aca/README.md#2-proxy%E5%8D%98%E4%BD%93%E3%81%AE%E3%83%93%E3%83%AB%E3%83%89)
2. Put a trusted localhost certificate and its private key in `.local/tls/cert.pem` and `.local/tls/key.pem`. Supply the Redis and OIDC settings to the Proxy process. Use the same `BACKEND_SERVICE_SECRET` as FastAPI. Generate separate random 32-byte values and Base64-encode them for `SESSION_SIGNING_KEY`, `REFRESH_ENCRYPTION_KEY` and `CSRF_SECRET`. [Development Proxy configuration](proxy/development.toml)
3. With FastAPI running, start the Proxy from the repository root. Open [https://localhost:9443/](https://localhost:9443/), sign in and confirm that your user ID appears.

```bash
/path/to/bare-app-proxy/target/release/bare-app-proxy --config proxy/development.toml
```

### Use Azure Key Vault for local development

Store a random value of at least 32 visible ASCII characters as `backend-service-secret` in your development vault. Sign in with an account that has permission to read it.

Setup only reads secrets from Key Vault.

```bash
az login
export APP_ENV=dev SECRET_PROVIDER=azure KEY_VAULT_URL=https://your-dev-vault.vault.azure.net
mise run setup -- quickstart
mise run dev
```

## Azure reference architecture

Use a sidecar-enabled Linux App Service with Bare App Proxy as the main container targeting port `8080`. The trusted ingress terminates HTTPS, and the gateway serves the built Vite frontend. FastAPI runs as an internal sidecar on port `8000`. [Azure App Service sidecars](https://learn.microsoft.com/en-us/azure/app-service/configure-sidecar) · [Upstream deployment reference](https://github.com/ymuichiro/bare-app-proxy/blob/f5c387db5611ef875c839106519dd291a9f63aca/docs/DEPLOYMENT.md#azure-app-service)

```mermaid
flowchart TD
    browser["Browser"]
    oidc["OIDC provider"]
    redis["Private Redis endpoint"]
    vault["Azure Key Vault"]
    blob["Azure Blob Storage · optional"]

    subgraph appservice["Azure App Service · Linux"]
        ingress["Trusted HTTPS ingress"]
        gateway["Bare App Proxy · main container :8080<br/>Serves the Vite frontend"]
        api["FastAPI · internal sidecar :8000"]
        ingress --> gateway
        gateway -->|"Authenticated API requests via localhost"| api
    end

    browser -->|HTTPS| ingress
    gateway <-->|OIDC| oidc
    gateway <-->|Sessions| redis
    api -->|"Read secret at startup using managed identity"| vault
    gateway -. Optional file transfer .-> blob
```

### Build the images

Set `server.public_origin` and `auth.session.issuer` to the public HTTPS origin in the production Proxy configuration. The build copies this file into the gateway image. Fetch the Trivy database with `mise run security-db` before the first build. [Production Proxy configuration](proxy/production.toml)

Build the Proxy image from its pinned commit, publish it to a registry and use its digest below. This command builds and checks separate `linux/amd64` gateway and backend images. [Pinned Proxy image build instructions](https://github.com/ymuichiro/bare-app-proxy/blob/f5c387db5611ef875c839106519dd291a9f63aca/README.md#2-proxy%E5%8D%98%E4%BD%93%E3%81%AE%E3%83%93%E3%83%AB%E3%83%89)

```bash
export HARDENED_PYTHON_IMAGE='ghcr.io/ymuichiro/secure-runtime-base-images-for-azure-app-service-python@sha256:5171b0f53832f0dfc6122863d77e7a87562b32f4d703183b635d6558e7ee573b'
export BARE_PROXY_IMAGE='registry.example/your-project/bare-app-proxy@sha256:<actual-digest>'
mise run images
```

The local image names are `seedvarin-backend:local` and `seedvarin-gateway:local`. The `app-template-*:local` aliases remain available for existing development scripts.

### Configure the deployment

- **Gateway.** Register the public origin's `/auth/callback` URL with your OIDC provider. Scope the Proxy's environment credentials to the gateway container. Supply a single authenticated Redis endpoint and the same service secret that FastAPI reads from Key Vault. [Production Proxy configuration](proxy/production.toml)
- **Internal API.** Set `APPLICATION_UPSTREAM=http://127.0.0.1:8000` on the gateway for App Service sidecar networking. The Compose reference connects to `http://backend:8000` by service name. Keep the backend port and internal routes private. [Compose reference](compose.yaml)
- **Key Vault.** Set `KEY_VAULT_URL` and grant the app's managed identity permission to read `backend-service-secret`. Set `AZURE_CLIENT_ID` for a user-assigned identity. [Azure Key Vault overview](https://learn.microsoft.com/en-us/azure/key-vault/general/overview)

Verify egress restrictions and Landlock on the target host. Run the smoke test against the actual HTTPS origin. See the [validation record](docs/VALIDATION.md) for what has been tested.

```bash
PROXY_SMOKE_ORIGIN=https://app.example.com mise run proxy-smoke
```

## Quality checks

The profile controls use fixed [Notelligent UI 1.1.0 components](frontend/src/vendor/notelligent-ui/README.md). The unmodified sources and checksums are retained with the frontend and included in the Vite build.

Fetch the Trivy database before the first run, then run the local quality gate. [Task definitions](mise.toml)

```bash
mise run security-db
mise run check
```

## Runtime archive packaging

v0.1.2 updates the runtime archive packaging. The bundled OCI images and API are version v0.1.1. You can create a separate archive with installation instructions, reference configuration and dependency notices from the verified OCI archive without changing its images or overwriting the input.

```bash
python3 scripts/package-release.py /path/to/verified-oci-release.tar.gz /path/to/new-release.tar.gz
```

## License

[MIT](LICENSE) for the application. The [vendored UI source](frontend/src/vendor/notelligent-ui/README.md) is identified separately.
