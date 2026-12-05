# 検証記録

2026 年 12 月 6 日に macOS arm64 で開発環境を検証した。mise 2026.12.3、CPython 3.13.13、uv 0.13.10、Node.js 24.23.0、pnpm 10.11.0、Trivy 0.76.2 を使用した。

## ローカル開発

| 項目 | 結果 |
|---|---|
| 初回セットアップ | 空の mise ツール領域で `mise install` に成功。新規展開先の `mise run sync` で Python とフロントエンドの固定済み依存を復元 |
| 品質ゲート | `mise run check` に成功。Ruff、Biome、SQLFluff、Pyright と TypeScript の strict 検査、pytest 13 件、Vitest 2 件、OpenAPI JSON と TypeScript 型の再生成一致、Semgrep CE、Trivy、Vite ビルド |
| FastAPI と Keychain | `mise run dev` でフロントエンドをビルドし、macOS Keychain のテスト専用資格情報で FastAPI を起動。直接の `/health` は 200、未認証の `/api/me` は 401 |
| Bare App Proxy | 公開ソースを認証なしで取得。GitHub のコミット ZIP と clone の 360 ファイルが一致。固定 Rust 1.94.1 でロックを使ってビルドし、同梱の `proxy/development.toml` で `--check-config` と起動に成功 |
| OAuth から API まで | Redis 8.2.2 と上流のローカル OIDC フィクスチャを接続。信頼済み HTTPS で Proxy の `/health/ready` が 200、未ログインの `/api/me` が 401。内蔵ブラウザーから Alice でログインし、`/app/` に戻ってユーザー ID が表示された。ログイン後の `/api/me` と CSS・JavaScript の配信は 200 |
| 内部ルート | Proxy 経由の `POST /internal/storage/authorize` は 404 |

Bare App Proxy は v0.1.0 ソースプレビューの固定コミットを使用した。OIDC はテスト専用アカウント、TLS は既存の信頼済みローカル CA から発行した `localhost` 証明書を使用した。 [公開ソース](https://github.com/ymuichiro/bare-app-proxy/tree/f5c387db5611ef875c839106519dd291a9f63aca)

標準ゲートとは別に開発依存も含めて検査したところ、Semgrep CE 1.187.0 が固定する MCP 1.29.0 に HIGH の CVE-2026-115563 が 1 件あった。この依存は本番用依存に含まれない。確認した Semgrep CE 1.188.0 も同じ MCP バージョンを固定していた。

## 本番用コンテナのローカル検証

公開 GHCR の Amazon Linux 2023 ベース Python イメージと、固定コミットから作ってループバック内のレジストリに登録した Bare App Proxy イメージを、どちらも digest 固定で `mise run images` に渡した。Docker Desktop 29.10.1 の `linux/amd64` 環境で backend と gateway のビルドが完了し、Trivy 0.76.2 で両イメージの HIGH/CRITICAL、構成、シークレットの検出は 0 件だった。脆弱性 DB の更新日時は 2026 年 12 月 5 日 13:13 UTC。

### バックエンド

ベースの Amazon Linux 2023 のリポジトリは `2023.12.20261204`。AWS が配布する `python3.13-3.13.18-1.amzn2023.0.2.x86_64` で CVE-2026-115791 を修正した。Expat は署名付きの AWS ソース RPM `expat-2.8.3-1.amzn2023.0.1.src.rpm` のパッケージ定義をもとに、上流タグ `R_2_11_0` とマージ済みの修正 4 件を使い、`expat-2.11.0-1.amzn2023.local.1.x86_64` をビルドした。RPM のテストに合格し、イメージ内の RPM データベースにパッケージ情報を保持した。 [AWS の Python 修正情報](https://alas.aws.amazon.com/AL2023/ALAS2023-2026-3561.html) · [Expat の修正 #1537](https://github.com/libexpat/libexpat/pull/1537) · [#1542](https://github.com/libexpat/libexpat/pull/1542) · [#1535](https://github.com/libexpat/libexpat/pull/1535) · [#1545](https://github.com/libexpat/libexpat/pull/1545)

ローカルの `x86_64` Linux ゲスト（カーネル `6.12.118+deb13-cloud-amd64`、Landlock ABI 6、Docker 26.1.5 の既定 seccomp と AppArmor）で、上流の Python・Node イメージの起動検証に合格した。上流 Python イメージでは、許可した CA ファイルと XML の読み込み、および許可外のパスの拒否を確認した。同じゲストで `mise run images` の出力を起動し、backend が UID/GID `10001:10001` と読み取り専用の条件で FastAPI モジュールを読み込み、Landlock で許可外のパスへのアクセスを拒否することを確認した。gateway も同じ権限設定で、同梱の本番設定ファイルの `--check-config` に合格した。

公開 Python イメージの GHCR digest は `sha256:5171b0f53832f0dfc6122863d77e7a87562b32f4d703183b635d6558e7ee573b`。認証なしで取得し、イメージの `org.opencontainers.image.revision` が上流コミット `3a10ffb3121da07e0182e440e2bccbf1c1bc08cf` と一致することを確認した。 [上流コミット](https://github.com/ymuichiro/hardened-container-base-images/commit/3a10ffb3121da07e0182e440e2bccbf1c1bc08cf) · [起動検査と公開ログ](https://github.com/ymuichiro/hardened-container-base-images/actions/runs/47549946934)

### Gateway

Docker Desktop 29.10.1 の `linux/amd64` エミュレーションで、公開コミット `f5c387db5611ef875c839106519dd291a9f63aca` から作成した Bare App Proxy の `proxy` イメージを入力として gateway をビルドした。入力と gateway の実行ファイル、および `Cargo.lock` とライセンスを含む `/app/build` の 625 ファイルの SHA-256 が一致した。読み取り専用、Capability Drop、no-new-privileges、ネットワークなしのコンテナで、UID/GID `10001:10001` の起動と `proxy/production.toml` の `--check-config` に成功した。静的ファイルは実行ユーザーから書き込めないことを確認した。

Trivy 0.76.2 の既存ゲートでは、Amazon Linux の 88 パッケージと Cargo の 402 レコードを検査し、HIGH/CRITICAL、構成、シークレットの検出は 0 件だった。使用した署名付きの `openssl-libs-3.5.8-1.amzn2023.0.5` は CVE-2026-107494 の修正版。CVE-2026-124709 は AWS の判定に加え、署名付きソース RPM のパッチ適用後のコードに発生条件となる処理が含まれないことを確認した。 [Amazon Linux の修正情報](https://alas.aws.amazon.com/AL2023/ALAS2023-2026-3560.html) · [AWS の CVE 判定](https://explore.alas.aws.amazon.com/CVE-2026-124709.html)

### 初期の Debian 版との比較

Docker Desktop 29.10.1 上の `linux/amd64` エミュレーションで backend イメージとフロントエンドのビルドステージをビルドした。backend は継承した `hardened-launch` 経由で Python 3.13.5 が UID と GID 10001 で起動し、読み取り専用のコンテナ内で FastAPI モジュールを読み込めた。エミュレーション環境では Landlock ABI 3 が利用できず、ファイル読み取り制限は無効だった。

初期の Debian 版を同じイメージ検査条件で調べると、backend と上流 Python ベースイメージの両方で同一の HIGH 82 件（ID 24 種）、CRITICAL 0 件が検出された。上流の同じソースを新しい Debian パッケージでビルドすると OpenSSL の 6 件が解消したが、HIGH 76 件（ID 22 種）が残った。いずれも Debian パッケージで、当時の Trivy データに修正版はなかった。

## 本番環境での受入

Azure Key Vault と Managed Identity、本番 IdP、クラウド配置先の Landlock と通信境界、Object Storage の転送は未検証。GitHub のリリースタグ用 Workflow と Dependabot も未実行。
