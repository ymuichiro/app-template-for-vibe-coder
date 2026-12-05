# Application Template

AI エージェントによるアプリ開発を想定した、FastAPI + Vite の最小構成。安全性を個々の業務コードだけに依存させず、既存の Proxy・コンテナ・設定管理・静的検査を組み合わせる。独自フレームワーク、SBOM、署名基盤、外部 SaaS スキャナーは追加しない。

## 構成

```text
Browser (HTTPS)
  └─ Bare App Proxy
       ├─ /app/・/static/   Vite の静的成果物
       ├─ /auth/           OIDC・Session（Proxy の責務）
       ├─ /api/            FastAPI（非公開）
       └─ /storage/        Object Storage（任意・初期状態では無効）

FastAPI
  ├─ Pydantic Settings（一般設定）
  ├─ Secrets → keyring / Azure Key Vault
  └─ hardened-container-base-images（本番ランタイム）
```

| 場所 | 内容 |
|---|---|
| `backend/app/settings.py` | Settings / Secrets / Provider・取得元の実装 |
| `backend/app/proxy_auth.py` | Proxy サービス認証、正規化済みユーザー ID の取得 |
| `backend/app/main.py` | 最小 API と内部 Storage Hook の安全なスタブ |
| `frontend/` | Vite、TypeScript strict、OpenAPI 型生成、型安全な API 通信 |
| `security/` | Trivy 設定、Semgrep CE のローカルルール・検査用例 |
| `scripts/`・`mise.toml` | ローカルと CI の共通実行タスク |
| `Dockerfile`・`compose.yaml` | backend / gateway のビルドと配置の参照構成 |
| `proxy/` | Bare App Proxy v1 接続用の設定 |
| `.github/` | 検査 Workflow と Dependabot |
| `AGENTS.md` | AI 開発時の必須事項 |

既存プロジェクトは再実装せず、以下を使用する。

- [hardened-container-base-images](https://github.com/ymuichiro/hardened-container-base-images)
- [bare-app-proxy](https://github.com/ymuichiro/bare-app-proxy)
- [Application 接続契約](https://github.com/ymuichiro/bare-app-proxy/blob/f5c387db5611ef875c839106519dd291a9f63aca/docs/INTEGRATION.md)

## 1. 初回セットアップ

macOS / Linux、`mise` 2026.12.3 以降、Git、Bash を用意する。実際に使う OS に対応する安全な Keyring バックエンドが必要。本番用 Docker イメージは `linux/amd64` を対象とする。

Python とフロントエンドの依存関係は、同梱の `backend/uv.lock` と `frontend/pnpm-lock.yaml` で固定済み。`frontend/openapi.json` と `frontend/src/api.generated.ts` も同梱している。

```bash
# clone または ZIP 展開後、プロジェクトルートで実行
# 自分で内容を確認してから trust する
mise trust
mise install
mise run sync
```

ZIP を新しいリポジトリとして使う場合は、展開先で `git init` を実行する。依存定義を変更したときは `mise run init` でロックと API 生成物を更新し、差分を確認する。依存インストールと `mise run security-db` での検査用 DB 取得にはネットワークが必要。通常の検査タスクは、導入済みの依存と DB を使用する。

初期導入時に Ruff / Biome のフォーマット差分が出た場合は、自動修正を確認したうえで確定する。

```bash
(cd backend && uv run --locked ruff check --fix . && uv run --locked ruff format .)
pnpm --dir frontend exec biome check --write src vite.config.ts
mise run generate-api
```

## 2. 開発環境のシークレット登録

一般設定は `Settings` のフィールドと既定値を変更する。シークレットは `Secrets` にのみ追加し、`validation_alias` にキー名を記載する。一般設定は必要な場合だけ環境変数で上書きする。`.env`、`.env.example`、シークレットの永続的な平文ファイルは作らない。

| 設定 | 既定値 |
|---|---|
| `APP_ID` | `com.example.app-template` |
| `APP_ENV` | `dev` |
| `SECRET_PROVIDER` | `keyring` |
| `PORT` | `8000`（ホスト開発用。本番 Docker CMD は 8000 固定） |
| `AZURE_AUTH_MODE` | `cli` |
| `KEY_VAULT_URL` | 未指定 |
| `AZURE_CLIENT_ID` | 未指定（必要な場合の User-assigned Managed Identity） |

アプリごとに `app_id` の既定値を変更する。Service は `<APP_ID>.<APP_ENV>`、Account は `validation_alias`。アプリ単位の名前空間であり、OS 上のアクセス権限の隔離ではない。

```bash
cd backend
uv run --locked keyring diagnose
uv run --locked keyring set com.example.app-template.dev BACKEND_SERVICE_SECRET
uv run --locked keyring set com.example.app-template.dev HOOK_SERVICE_SECRET
cd ..
```

2つの値は別々の十分ランダムな 32 文字以上の可視 ASCII とする。登録時は CLI の対話入力を使用し、コマンド引数・ログ・チャットに値を含めない。Keyring は OS を固定せず自動選択し、取得側で既知の安全な OS バックエンドであることを確認する。null・plaintext・未知・複数バックエンドの Chain は失敗扱い。`PYTHON_KEYRING_BACKEND` の設定は不要。Keyring のプラグインや設定ファイル、Python 環境も信頼済みであることが前提であり、この確認は悪意のあるコードに対するサンドボックスではない。

macOS の場合、`security find-generic-password -s com.example.app-template.dev -a BACKEND_SERVICE_SECRET` で値を表示せず登録情報を確認可能。Keychain がロック解除され、使用する Python 実行ファイルへのアクセス許可があれば通常は毎回 sudo 不要。

## 3. ローカル動作確認

```bash
mise run dev
# 別のターミナル
curl --fail http://127.0.0.1:8000/health
curl -i http://127.0.0.1:8000/api/me  # 401 が正常
```

`dev` はフロントエンドをビルドし、loopback に API を起動する。認証のバイパスはない。ホスト側の Keyring をコンテナにマウントしない。開発中の Vite ビルドを更新したければ別ターミナルで `pnpm --dir frontend run watch` を使用する。

### Bare App Proxy を経由した動作確認

Bare App Proxy の公開ソースプレビュー v0.1.0 を使用する。別の作業ディレクトリで公開リポジトリを clone し、以下のコミットからビルドする。Rustup と OS に応じたビルド依存を用意する。 [上流のビルド手順](https://github.com/ymuichiro/bare-app-proxy/blob/f5c387db5611ef875c839106519dd291a9f63aca/README.md#2-proxy単体のビルド)

```bash
git clone https://github.com/ymuichiro/bare-app-proxy.git
cd bare-app-proxy
git checkout --detach f5c387db5611ef875c839106519dd291a9f63aca
cargo +1.94.1 build --release --locked
```

Redis と HTTPS の OIDC Provider を用意する。Provider には Confidential Client を登録し、コールバック URL を `https://localhost:9443/auth/callback` に設定する。Proxy 設定は `openid`、`profile`、`offline_access` スコープを要求する。Provider がこれらのスコープと Authorization Code + PKCE S256、RS256 の ID Token を提供することを確認する。 [Proxy 設定仕様](https://github.com/ymuichiro/bare-app-proxy/blob/f5c387db5611ef875c839106519dd291a9f63aca/docs/CONFIGURATION.md)

テンプレートのルートに戻り、ブラウザーが信頼する `localhost` 用の TLS 証明書と秘密鍵を `.local/tls/cert.pem` と `.local/tls/key.pem` に配置する。信頼済みのローカル CA と `mkcert` が既にある環境では、次のコマンドで発行できる。

```bash
mkdir -p .local/tls
mkcert -cert-file .local/tls/cert.pem -key-file .local/tls/key.pem localhost
```

別ターミナルで `mise run dev` を先に起動する。これで `frontend/dist/index.html` と `frontend/dist/assets/` が生成される。Proxy の TLS と配信ディレクトリはカレントディレクトリからの相対パスなので、**テンプレートのルートから** Proxy を起動する。

Proxy を起動するプロセスに以下の環境変数を渡す。開発専用の資格情報を使い、起動時の対話入力やシークレット注入で渡す。秘密の値は `.env` やログへ出力しない。FastAPI はセクション 2 で設定した Keyring を引き続き使用する。

| 変数 | 値 |
|---|---|
| `REDIS_URL` | 専用の Redis 接続 URL |
| `OIDC_ISSUER` | 登録した Provider の HTTPS issuer |
| `OIDC_CLIENT_ID`・`OIDC_CLIENT_SECRET` | 登録した Confidential Client の資格情報 |
| `SESSION_SIGNING_KEY`・`REFRESH_ENCRYPTION_KEY`・`CSRF_SECRET` | それぞれ個別に生成したランダムな 32 バイトの Base64 |
| `BACKEND_SERVICE_SECRET` | セクション 2 で Keyring に登録した同名の値 |

```bash
# Proxy をビルドしたディレクトリの絶対パス
proxy_bin=/absolute/path/to/bare-app-proxy/target/release/bare-app-proxy
"$proxy_bin" --config proxy/development.toml --check-config
"$proxy_bin" --config proxy/development.toml
```

別ターミナルで `curl --fail https://localhost:9443/health/ready` が成功し、未ログインの `curl -i https://localhost:9443/api/me` が 401 になることを確認する。ブラウザーで `https://localhost:9443/` を開くと IdP の認証画面へ移動する。ログイン後、アプリ画面にユーザー ID が表示される。

Proxy は `frontend/dist/assets/` を `/static/assets/` に配信し、`openapi-fetch` は同一オリジンの `/api/**` を使用する。API を変更したら `mise run generate-api` を実行する。フロントエンドにシークレットや内部接続先を持たせない。

## 4. 品質・セキュリティ検査

| タスク | 内容 |
|---|---|
| `mise run lint` | Ruff（Bandit 由来の `S` 含む）、Biome、SQLFluff |
| `mise run typecheck` | Pyright strict、tsc strict |
| `mise run test` | pytest、Vitest |
| `mise run generate-api` | FastAPI → OpenAPI → openapi-typescript |
| `mise run security-db` | Trivy の脆弱性 DB 取得・更新（例外的にネットワーク使用） |
| `mise run security` | ローカル Semgrep CE、Trivy の Secret Detection / SCA / misconfiguration |
| `mise run check` | バージョン・生成物差分・禁止ファイル・品質・セキュリティ・ビルド |
| `mise run images` | amd64 コンテナビルド、実イメージ検査、ランタイム起動確認 |
| `mise run proxy-smoke` | 実 Proxy の偽装ヘッダー・内部ルート・トラバーサル拒否の確認 |

検査用データベースがない場合は先に `mise run security-db`。検査は失敗時に非ゼロ終了する。脆弱性・構成検査のゲートは HIGH/CRITICAL、シークレット検査は全 severity。検査結果を外部サービスに送信しない。Semgrep Registry や Semgrep Cloud、Gitleaks / Betterleaks、Bandit 単体、SBOM は採用しない。Semgrep CE のメトリクス・バージョン確認を無効化し、Trivy は DB 更新と検査を分離し、オフラインモード・テレメトリ無効化・DB/チェック更新スキップを使用する。これらの CLI フラグはネットワーク遮断の保証ではない。厳密な要件では、依存と DB の取得後に検査プロセスの外向き通信を OS / Firewall で拒否する。

SQLFluff は独立した `.sql`、Ruff / Semgrep は Python の SQL 文字列や危険な呼び出しを検査する。ローカルルールは SQL 文字列連結・`SELECT *`・条件なし UPDATE/DELETE・ループ中のクエリ・無制限 `fetchall` 候補、動的パス操作、危険なアーカイブ展開等を対象とする。完全なデータフロー検査や SQL の実行計画検査ではない。SQL はパラメーター化し、重要なクエリは実データの `EXPLAIN` で確認する。ルールは実際のアプリに合わせて狭く改善し、無条件に除外しない。

### CI

`.github/workflows/check.yaml` は `v1.2.3` 形式のリリースタグを push したときのみ、GitHub ホストの `ubuntu-latest` で実行する。Git 管理対象・ツールのバージョン設定・Bash 構文を確認し、固定済みの Python 依存関係でバックエンドのテストと OpenAPI JSON の差分確認を行う。通常の PR やブランチへの push 前は手元で `mise run check` を実行する。フロントエンドのビルドやセキュリティ検査も手元の品質ゲートで行う。依存インストールやジョブ状態は GitHub に送られる。GitHub Actions と Dependabot は GitHub サービスへの通信を伴う運用上の例外。

Dependabot は uv、npm/pnpm、Docker、GitHub Actions を週次確認する。Dockerfile の ARG で指定する外部イメージや mise のツール定義をすべて自動更新できるわけではないため、digest / mise の更新もレビューする。

## 5. 本番

本番の非機密環境変数：`APP_ENV=prod`、`SECRET_PROVIDER=azure`、`AZURE_AUTH_MODE=managed_identity`、`KEY_VAULT_URL`。開発中だけ Azure CLI 認証を使うことも可能。Key Vault はアプリ・環境ごとに分離し、対象 Managed Identity に必要な Secret Get 権限のみを付与する。Key Vault には以下を登録する。

- `backend-service-secret`
- `hook-service-secret`

`Secrets.validation_alias` を小文字にして `_` を `-` に変換する。列挙せず個別に取得し、起動時にプロセス内メモリで保持する。取得できない場合は起動失敗。ローテーションは再起動・再配置によって反映する。Azure 側から Keyring へのフォールバックは禁止。

### イメージ

`mise run images` に、検証する上流イメージの **registry digest** を渡す。

`HARDENED_PYTHON_IMAGE` には、Amazon Linux 2023 ベースの `linux/amd64` Python イメージを指定する。以下の digest は公開済み。Python と Expat の版、ローカルで確認した内容は検証記録を参照。 [上流のイメージ利用手順](https://github.com/ymuichiro/hardened-container-base-images) · [検証記録](docs/VALIDATION.md)

`BARE_PROXY_IMAGE` はセクション 3 の固定コミットを使い、Bare App Proxy のチェックアウトで作成する。`registry.example/your-project` は利用するレジストリのパスに置き換える。

```bash
proxy_tag='registry.example/your-project/bare-app-proxy:0.1.0'
docker build --platform linux/amd64 --target proxy -t "$proxy_tag" .
docker push "$proxy_tag"
```

テンプレートのルートに戻り、`docker push` が出力した digest を `BARE_PROXY_IMAGE` に指定する。

```bash
export HARDENED_PYTHON_IMAGE='ghcr.io/ymuichiro/secure-runtime-base-images-for-azure-app-service-python@sha256:5171b0f53832f0dfc6122863d77e7a87562b32f4d703183b635d6558e7ee573b'
export BARE_PROXY_IMAGE='registry.example/your-project/bare-app-proxy@sha256:<actual-digest>'
mise run images
```

gateway は `BARE_PROXY_IMAGE` から Bare App Proxy の実行ファイル、依存ロックとライセンス、静的ファイルを取り出して使う。実行環境は Amazon Linux 2023 Minimal の固定 digest と `2023.12.20261204` の公式リポジトリを使用し、署名付きの OpenSSL、zlib、zstd を導入する。上流と同じ起動コマンドで UID/GID `10001:10001` として動く。Amazon Linux を更新するときは、ベースイメージの digest、リポジトリの日付、パッケージの版を照合し、イメージ検査を再実行する。

`mise.toml` の Python 系列、Node、uv、pnpm をビルド引数として渡し、イメージ内の実バージョンを検査する。backend の Python は、上流が配布するセキュリティ更新を取り込めるよう **major.minor (3.13)** の一致を確認する。ベースイメージは digest で固定する。Node と uv、pnpm は設定したバージョンの一致を検証する。Docker 内に mise は配置しない。1つの Dockerfile に backend / gateway target があるため現時点では bake HCL は追加しない。

`compose.yaml` はネットワーク境界と起動設定の参照であり、Managed Identity が提供されない一般 Docker ホストでそのまま稼働させるものではない。Azure の配置先では [Proxy 配置仕様](https://github.com/ymuichiro/bare-app-proxy/blob/main/docs/DEPLOYMENT.md) を確認し、Private Backend、信頼済み TLS 終端、Redis、Storage、IAM、外向き通信制限を設定する。Proxy と backend の実通信を試験する。`PUBLIC_ORIGIN` と `auth.session.issuer` は一致させ、`proxy/production.toml` の origin 例を置換する。Proxy 以外を Internet に公開しない。

backend イメージの Landlock が配置先で有効であることを確認する（上流の現行仕様では無効時に起動継続する場合がある）。コンテナの OS 制御は RCE の万能な防御ではない。非 root、読み取り専用、Capability Drop、no-new-privileges、リソース上限を維持する。外向き通信制限と本番 IAM は配置側で必須。通常の Compose bridge は egress allowlist ではない。

### ファイル転送

業務アプリによるファイルパス操作を禁止し、ファイル本体は Proxy と Object Storage 間だけで扱う。`proxy/storage.optional.toml` に上流仕様に沿ったオプトイン設定例を同梱。初期状態は無効。業務側に所有者・認可・状態管理・完了の冪等性と復旧を実装するまで有効化しない。内部 Hook は正しい専用トークンがあっても拒否するスタブ。ファイル内容の検査が必要な場合は隔離・検査経路を別途構築する。

## 6. 検証状況

macOS で Keychain、公開版 Bare App Proxy、Redis、ローカル OIDC Provider を接続し、信頼済みの localhost HTTPS で動作確認した。実施範囲と本番環境で残る確認項目は [検証記録](docs/VALIDATION.md) を参照。

## ライセンス

[MIT License](LICENSE)
