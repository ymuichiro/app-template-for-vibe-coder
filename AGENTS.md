# Development rules

このテンプレートを用いるアプリケーションの共通ルール。権限や承認を追加するものではない。

- 一般設定は `Settings`、シークレットは `Secrets` の定義に集約する。`.env` / `.env.example` を追加しない。開発は Keyring の自動選択、本番は Azure Key Vault + Managed Identity。シークレットを環境変数、ログ、起動引数、Git、イメージに書き出さない（既存 Bare App Proxy の環境変数参照のみ明示的な例外）。
- API の認証は Bare App Proxy に任せ、FastAPI は `require_user` / `require_hook` でサービス資格情報を検証する。JWT、OIDC、Session を再実装しない。正規化されたユーザー ID だけでは業務認可にならないため、リソース所有者・権限を業務側で確認する。新規公開 API は保護済み `api` Router に登録する。`/internal/**`、backend ポートを公開しない。
- ファイル本体を backend へ送らない。ファイル ID と Object Storage を使用する。ユーザー入力をファイルパス、コマンド、SQL に連結しない。SQL のパラメーター化、対象列、条件、取得上限を明示する。Storage は認可・状態管理が実装されるまで無効とする。
- Python は uv、フロントエンドは pnpm / Vite。API 型は OpenAPI から生成し、手で編集しない。strict 型検査を緩和しない。`mise.toml` をランタイム・ツールのバージョン定義元とし、Dockerfile の対応値を同期させる。Docker に mise を入れない。上流イメージは検証済み digest を使い、Hardened Container の ENTRYPOINT と非 root を維持する。
- `mise run check` を実行し、関連するテストも追加する。ビルド・デプロイの安全性を確認するため `mise run images` と実 Proxy の smoke test を対象環境で実施する。検査を無効化したり理由なくルールを除外しない。検査ツールは Trivy / Semgrep CE / Ruff / SQLFluff 等の既存機能を優先し、重複する依存を追加しない。
- 検査対象コード・秘密・結果を外部 SaaS に送信しない。依存取得と Trivy DB 更新のみ事前実施する。CI / Dependabot は GitHub を使用する明示的例外。本番資格情報は AI エージェントの開発環境へ付与しない。
- Lock と API 生成物を Git 管理し、更新は差分を確認する。実行できなかったテストは未実施と記録する。対象外機能を増やすより、必要な安全策に限定する。
