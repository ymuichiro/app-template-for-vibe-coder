# 検証記録

2026 年 12 月 6 日にローカルで検証した。Python ベースの digest は `sha256:5171b0f53832f0dfc6122863d77e7a87562b32f4d703183b635d6558e7ee573b`。 [上流のビルドと起動検査](https://github.com/ymuichiro/hardened-container-base-images/actions/runs/47549946934)

## 初期構成

- テスト用 OIDC Provider へのログイン後、ブラウザーで `/app/` への遷移とユーザー ID の表示を確認した。 [Proxy の固定コミット](https://github.com/ymuichiro/bare-app-proxy/tree/f5c387db5611ef875c839106519dd291a9f63aca)
- x86_64 Linux ゲストで非 root、読み取り専用の起動と Landlock のアクセス制限を確認した。Docker Desktop の `linux/amd64` イメージでは、Trivy 0.76.2 の HIGH/CRITICAL、構成、シークレット検査の検出は 0 件だった。

## 簡素化後

- macOS arm64 で `mise run check` が通過した。Python 12 件、フロントエンド 2 件が成功し、OpenAPI と生成済み TypeScript 型が一致した。Keychain での起動、ヘルスチェック、未認証の `401`、プロフィール取得を確認した。
- Docker Desktop の `linux/amd64` で `mise run images` と `mise run proxy-smoke` が通過した。この環境では Landlock のファイル読み取り制限は利用できなかった。
- テスト用 OIDC Provider 経由で、ログインから認証後のプロフィール取得と静的ファイル配信までを HTTP で確認した。画面表示は未確認。Azure CLI と Managed Identity の選択、Key Vault の資格情報取得は SDK のモックで検証した。

実環境の Key Vault と Managed Identity、本番 IdP、配置先の Landlock と外向き通信制限は未検証。リリースタグ用 Workflow は未実行。

## 開発用シークレットの対話登録

2026 年 12 月 7 日、macOS arm64 で入力の非表示、不正値の拒否、キーチェーンへの保存、再実行時のスキップ、FastAPI からの読み取りを確認した。テスト用項目は削除済み。Linux の実ストアは未検証。

mise 2026.11.3 で `mise run check` が通過した。バックエンド 20 件（対話登録 7 件）とフロントエンド 2 件が成功した。
