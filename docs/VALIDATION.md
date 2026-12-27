# Validation record

Local validation ran on December 6, 2026, using the Python base image digest `sha256:5171b0f53832f0dfc6122863d77e7a87562b32f4d703183b635d6558e7ee573b`. [Upstream build and startup checks](https://github.com/ymuichiro/hardened-container-base-images/actions/runs/47549946934)

## Initial configuration

- After signing in to a test OIDC provider, the browser redirected to `/app/` and displayed the user ID. [Pinned Proxy commit](https://github.com/ymuichiro/bare-app-proxy/tree/f5c387db5611ef875c839106519dd291a9f63aca)
- An x86_64 Linux guest verified non-root execution, read-only startup, and Landlock access restrictions. Trivy 0.76.2 reported zero HIGH or CRITICAL vulnerability findings, configuration findings, or secret findings for the `linux/amd64` image built with Docker Desktop.

## After simplification

- On macOS arm64, `mise run check` passed with 12 Python tests and 2 frontend tests. The generated TypeScript types matched the OpenAPI schema. The app started with Keychain and returned the expected health, unauthenticated `401`, and profile responses.
- On Docker Desktop for `linux/amd64`, `mise run images` and `mise run proxy-smoke` passed. Landlock file-read restrictions were unavailable in that environment.
- HTTP checks with a test OIDC provider covered sign-in, authenticated profile retrieval, and static asset delivery. The UI was unverified in this pass. SDK mocks covered selection of Azure CLI and managed identity credentials and retrieval of secrets from Key Vault.

Live Key Vault and managed identity integration, the production identity provider, and deployment-specific Landlock and outbound network restrictions remain unverified. The release-tag workflow has yet to run.

## Interactive development secret setup

On December 7, 2026, validation on macOS arm64 covered hidden input, invalid value rejection, Keychain storage, skipping existing entries on rerun, and FastAPI reading the stored values. The test entries were removed. Linux credential stores remain unverified.

`mise run check` passed with mise 2026.11.3, covering 20 backend tests, including 7 interactive setup tests, and 2 frontend tests.

## v0.1.2 packaging update

The runtime archive includes deployment instructions, reference configuration and license notices. The bundled OCI images are byte-identical to v0.1.1.

- On December 16, 2026, isolated Linux amd64 images on Docker Desktop were exercised over HTTP with test OIDC, authenticated Redis and synthetic Managed Identity and Key Vault. Gateway-to-backend authorization, profile retrieval, rejection of mismatched credentials, startup failure after identity rejection and recovery were all verified.
- On December 21, 2026, the same gateway OCI static assets were exercised in the browser with a synthetic loopback API. The 1280 px layout covered sign-in, successful display, retries after 503 or incomplete 200 responses, 401 and focus after retry, loading and success. The 320 px dark layout covered long-ID wrapping, literal tag-like text and horizontal overflow. Retry and focus after the 10-second timeout were also verified.

Landlock was unavailable for the Linux amd64 OCI under emulation on the Docker Desktop arm64 host. Native Linux amd64 enforcement must be verified on the target host. Live Managed Identity, Key Vault, IdP, outbound network restrictions and deployed browser authentication remain unverified. The release-tag workflow has not run.
