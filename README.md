# Application Template

FastAPI と Vite を Bare App Proxy で接続するアプリケーションテンプレート。

## セットアップ

macOS または Linux に `mise` 2026.12.3 以降、Git、Bash を用意する。

```bash
mise trust
mise install
mise run sync
```

## 開発

### Keyring（既定）

セットアップ後、リポジトリのルートで実行する。

```bash
mise run secrets-setup
mise run dev
```

未登録の項目だけ説明付きで表示し、入力値を非表示のまま OS の資格情報ストアに登録する。登録先は `<APP_ID>.dev`。登録と起動で同じ `APP_ID` を使う。 [シークレットの定義](backend/app/settings.py)

保存先は macOS キーチェーン、Linux の Secret Service または KWallet。Keyring が複数の保存先を選ぶ場合は、登録時と起動時に `PYTHON_KEYRING_BACKEND` で同じバックエンドを指定する。Secret Service の指定例は `keyring.backends.SecretService.Keyring`。

### Azure CLI

開発用 Key Vault の `backend-service-secret` にランダムな 32 文字以上の可視 ASCII を登録し、取得権限のあるアカウントでサインインする。

```bash
az login
APP_ENV=dev SECRET_PROVIDER=azure KEY_VAULT_URL=https://your-dev-vault.vault.azure.net mise run dev
```

### Proxy でログイン

Bare App Proxy のコミット `f5c387d` をビルドし、Redis と HTTPS の OIDC Provider を用意する。Confidential Client のコールバックは `https://localhost:9443/auth/callback`。信頼済みの localhost 証明書と秘密鍵は `.local/tls/cert.pem` と `.local/tls/key.pem` に置く。 [固定版のビルド手順](https://github.com/ymuichiro/bare-app-proxy/blob/f5c387db5611ef875c839106519dd291a9f63aca/README.md#2-proxy単体のビルド)

開発用設定が参照する Redis と OIDC の値を Proxy に渡す。`BACKEND_SERVICE_SECRET` には FastAPI と同じ値を使う。`SESSION_SIGNING_KEY`、`REFRESH_ENCRYPTION_KEY`、`CSRF_SECRET` は、それぞれ別のランダムな 32 バイトを Base64 で表す。 [開発用 Proxy 設定](proxy/development.toml)

FastAPI を起動した状態で、テンプレートのルートから実行する。

```bash
/path/to/bare-app-proxy/target/release/bare-app-proxy --config proxy/development.toml
```

`https://localhost:9443/` でログインし、ユーザー ID の表示を確認する。

## 品質チェック

初回は `mise run security-db`、続いて `mise run check` を実行する。 [タスク定義](mise.toml)

## 本番

`KEY_VAULT_URL` を設定し、Managed Identity に `backend-service-secret` の取得権限を付ける。ユーザー割り当て ID には `AZURE_CLIENT_ID` を指定する。

固定コミットからビルドした Proxy イメージをレジストリに登録し、2 つの digest を指定して `linux/amd64` イメージを作る。 [Proxy のイメージビルド](https://github.com/ymuichiro/bare-app-proxy/blob/f5c387db5611ef875c839106519dd291a9f63aca/README.md#2-proxy単体のビルド)

```bash
export HARDENED_PYTHON_IMAGE='ghcr.io/ymuichiro/secure-runtime-base-images-for-azure-app-service-python@sha256:5171b0f53832f0dfc6122863d77e7a87562b32f4d703183b635d6558e7ee573b'
export BARE_PROXY_IMAGE='registry.example/your-project/bare-app-proxy@sha256:<actual-digest>'
mise run images
```

`server.public_origin` と `auth.session.issuer` を配置先の HTTPS origin に設定する。Proxy は信頼済みの TLS 終端からだけ接続できるようにし、backend は非公開にする。配置先の外向き通信制限と Landlock を確認し、実際の origin を指定して検査する。 [配置の参照構成](compose.yaml) · [本番用 Proxy 設定](proxy/production.toml)

```bash
PROXY_SMOKE_ORIGIN=https://app.example.com mise run proxy-smoke
```

[検証記録](docs/VALIDATION.md) · [MIT License](LICENSE)
