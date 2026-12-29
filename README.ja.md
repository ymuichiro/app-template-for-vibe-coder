# Seedvarin · App Template for Vibe Coding

[English](README.md) · [Azure の構成図](README.md#azure-reference-architecture) · [MIT ライセンス](LICENSE)

FastAPI と Vite を Bare App Proxy でつなぐ、AI と一緒にアプリを開発するためのオープンソーステンプレートです。OIDC ログインとセッション、静的ファイルの配信を Proxy に任せ、画面や業務フローの実装に集中できます。FastAPI は確認済みのユーザー ID を受け取り、アプリ側で各リソースへのアクセス権限を判定します。Vite 側の API 型は OpenAPI から生成します。

アップロードやダウンロードが必要になったら、Proxy から Azure Blob Storage または Amazon S3 へのファイル転送を追加できます。アプリは連携フックを通じてファイル情報とアクセス権限を管理します。テンプレートの初期構成ではログインと API 転送を有効にしています。 [Bare App Proxy の連携ガイド](https://github.com/ymuichiro/bare-app-proxy/blob/f5c387db5611ef875c839106519dd291a9f63aca/docs/INTEGRATION.md)

ビルド済みOCIイメージを導入する場合は、実行版アーカイブに同梱する[配布手順](docs/RELEASE.md)を参照してください。

## クイックスタート

macOS または Linux に Git、Bash、mise 2026.12.3 以降を用意します。リポジトリのルートで実行します。

```bash
mise trust
mise install
mise run sync
mise run setup -- quickstart
mise run dev
```

クイックスタートでは既定値を使い、不足している必須項目だけを入力します。`mise run setup` でメニューを開くか、`mise run setup -- status`（状況確認）、`mise run setup -- all`（全項目）、`mise run setup -- group basic`（グループ指定）を実行します。

一般設定の変更は Git 管理外の `.local/settings.json` に保存します。環境変数が優先されます。シークレットは入力を隠し、macOS キーチェーン、Linux の Secret Service または KWallet の `<APP_ID>.dev` に保存します。Keyring が複数の保存先を選ぶ場合は、登録と起動で同じ `PYTHON_KEYRING_BACKEND` を指定します。

項目の追加先は [Settings または Secrets](backend/app/settings.py) です。`description` に説明、`json_schema_extra` に `group` と `quickstart` を指定します。既定値がない項目は必須です。

### 旧 Application Template からの引き継ぎ

旧版の `APP_ID` と `APP_ENV`、Keyring または Key Vault、Redis、公開 origin と OIDC 設定を使用します。既定の Keyring サービスは `com.example.app-template.dev` です。旧版のブラウザーセッションを引き継ぐときは、同じ Redis キー接頭辞とセッション・更新・CSRF の各鍵を使います。保存済みのシークレットやコールバックの再登録は不要です。

### Proxy でログインする

1. Bare App Proxy のコミット `f5c387d` をビルドし、Redis と HTTPS の OIDC プロバイダーを用意します。Confidential Client のコールバックに `https://localhost:9443/auth/callback` を登録します。 [固定版のビルド手順](https://github.com/ymuichiro/bare-app-proxy/blob/f5c387db5611ef875c839106519dd291a9f63aca/README.md#2-proxy単体のビルド)
2. 信頼済みの localhost 証明書と秘密鍵を `.local/tls/cert.pem` と `.local/tls/key.pem` に置きます。Redis と OIDC の設定は Proxy プロセスに渡し、`BACKEND_SERVICE_SECRET` には FastAPI と同じ値を使います。`SESSION_SIGNING_KEY`、`REFRESH_ENCRYPTION_KEY`、`CSRF_SECRET` にはそれぞれ異なるランダムな 32 バイトを用意し、Base64 で渡します。 [開発用 Proxy 設定](proxy/development.toml)
3. FastAPI を起動した状態で、リポジトリのルートから Proxy を起動します。 [https://localhost:9443/](https://localhost:9443/) でログインし、ユーザー ID が表示されることを確認します。

```bash
/path/to/bare-app-proxy/target/release/bare-app-proxy --config proxy/development.toml
```

### ローカル開発で Azure Key Vault を使う

開発用 Key Vault の `backend-service-secret` にランダムな 32 文字以上の可視 ASCII を登録し、取得権限のあるアカウントでサインインします。

セットアップでは Key Vault からシークレットを読み取るだけです。

```bash
az login
export APP_ENV=dev SECRET_PROVIDER=azure KEY_VAULT_URL=https://your-dev-vault.vault.azure.net
mise run setup -- quickstart
mise run dev
```

## Azure の参照構成

Linux の Azure App Service で Bare App Proxy をメインコンテナのポート `8080`、FastAPI を内部サイドカーのポート `8000` で動かす参照構成です。信頼済みの入口で HTTPS を終端し、Proxy が Vite のビルド結果を配信します。FastAPI は起動時にマネージド ID で Key Vault からシークレットを取得します。 [構成図](README.md#azure-reference-architecture) · [Azure App Service のサイドカー](https://learn.microsoft.com/ja-jp/azure/app-service/configure-sidecar)

### イメージをビルドする

本番用 Proxy 設定で `server.public_origin` と `auth.session.issuer` に公開 HTTPS オリジンを指定します。このファイルはビルド時に Gateway イメージへコピーされます。初回は `mise run security-db` で Trivy のデータベースを取得します。 [本番用 Proxy 設定](proxy/production.toml)

固定コミットの Proxy イメージをビルドしてレジストリに登録し、その digest を指定します。以下のコマンドで `linux/amd64` の Gateway と Backend イメージをビルド、検査します。 [固定版のビルド手順](https://github.com/ymuichiro/bare-app-proxy/blob/f5c387db5611ef875c839106519dd291a9f63aca/README.md#2-proxy単体のビルド)

```bash
export HARDENED_PYTHON_IMAGE='ghcr.io/ymuichiro/secure-runtime-base-images-for-azure-app-service-python@sha256:5171b0f53832f0dfc6122863d77e7a87562b32f4d703183b635d6558e7ee573b'
export BARE_PROXY_IMAGE='registry.example/your-project/bare-app-proxy@sha256:<actual-digest>'
mise run images
```

ローカルビルド名は `seedvarin-backend:local` と `seedvarin-gateway:local`。既存の開発スクリプト向けに `app-template-*:local` の別名も付きます。

### 配置時の設定

- **Gateway**。公開オリジンの `/auth/callback` URL を OIDC プロバイダーに登録します。環境変数の資格情報は Gateway コンテナのみに設定します。認証付きの単一 Redis エンドポイントと、FastAPI が Key Vault から読み取るものと同じサービス資格情報を設定します。 [本番用 Proxy 設定](proxy/production.toml)
- **内部 API**。App Service のサイドカー構成では Gateway に `APPLICATION_UPSTREAM=http://127.0.0.1:8000` を設定します。Compose の参照構成はサービス名 `backend` を使います。FastAPI のポートと内部ルートは非公開にします。 [Compose 参照構成](compose.yaml)
- **Key Vault**。`KEY_VAULT_URL` を設定し、アプリのマネージド ID に `backend-service-secret` の取得権限を付けます。ユーザー割り当て ID を使う場合は `AZURE_CLIENT_ID` も指定します。

配置先の外向き通信制限と Landlock を確認し、実際の HTTPS オリジンに対してスモークテストを実行します。 [検証記録](docs/VALIDATION.md)

```bash
PROXY_SMOKE_ORIGIN=https://app.example.com mise run proxy-smoke
```

## 品質チェック

プロフィール画面では固定版の [Notelligent UI 1.1.0 の共通部品](frontend/src/vendor/notelligent-ui/README.md) を使用します。元のCSS・ESM・型宣言とチェックサムをフロントエンドに同梱し、Viteでビルドします。

初回は Trivy のデータベースを取得してから、ローカルの品質チェックを実行します。 [タスク定義](mise.toml)

```bash
mise run security-db
mise run check
```

## 実行版アーカイブへの同梱

v0.1.2 は実行版アーカイブの包装更新です。内包イメージとAPIの版は v0.1.1 です。検証済みのOCIアーカイブから、イメージを変更せずに導入手順・参照構成・依存通知を同梱した別のアーカイブを作成できます。元ファイルの上書きはできません。

```bash
python3 scripts/package-release.py /path/to/verified-oci-release.tar.gz /path/to/new-release.tar.gz
```
