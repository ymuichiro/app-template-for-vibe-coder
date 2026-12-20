# Development rules

These rules apply to applications built from this template. They grant no additional permissions or approvals.

- Keep general configuration in `Settings` and secrets in `Secrets`. For development, use Keyring with automatic backend selection or Azure CLI with a development Key Vault. For production, use a managed identity and a production Key Vault. Do not add `.env` or `.env.example`. Keep secrets out of environment variables, logs, startup arguments, Git, and container images. Environment variables read by Bare App Proxy are the only exception.
- Let Bare App Proxy authenticate API requests. FastAPI verifies the service credential through `require_user`. Register public endpoints on the protected `api` router and enforce resource authorization in the application. Keep `/internal/**` and the backend port private.
- Do not concatenate user input into file paths, commands, or SQL. Keep file contents out of the backend.
- Use uv for Python and pnpm with Vite for the frontend. Generate API types from OpenAPI and maintain strict type checking. Manage tool versions in `mise.toml`. Pass verified upstream image digests to `mise run images` and preserve the hardened container's `ENTRYPOINT` and non-root user.
- Run `mise run check` and relevant tests. For changes to builds or deployment, run `mise run images` and smoke-test an actual Proxy instance. Prefer built-in Trivy and Ruff checks and avoid redundant dependencies.
- Keep code under inspection, secrets, and results out of external SaaS. Limit advance downloads to dependencies and Trivy database updates. GitHub use for CI and Dependabot is an explicit exception. Keep production credentials out of AI agent development environments.
- Track lockfiles and generated API artifacts in Git and review their diffs when they change. Record any tests you could not run. Limit changes to the safeguards required by the task.
