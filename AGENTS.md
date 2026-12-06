# Development rules

このテンプレートを用いるアプリケーションの共通ルール。権限や承認を追加するものではない。

- 一般設定は `Settings`、シークレットは `Secrets` に集約する。開発では Keyring の自動選択か Azure CLI と開発用 Key Vault、本番では Managed Identity と本番用 Key Vault を使う。`.env` / `.env.example` を追加しない。秘密を環境変数、ログ、起動引数、Git、イメージに書き出さない。Bare App Proxy が読み取る環境変数だけを例外とする。
- API の認証は Bare App Proxy に任せ、FastAPI は `require_user` でサービス資格情報を照合する。公開 API は保護済みの `api` Router に登録し、リソースへの権限は業務側で確認する。`/internal/**` と backend ポートは非公開にする。
- ユーザー入力をファイルパス、コマンド、SQL に連結しない。ファイル本体は backend へ送らない。
- Python は uv、フロントエンドは pnpm / Vite。API 型は OpenAPI から生成し、strict 型検査を維持する。ツールの版は `mise.toml` で管理する。`mise run images` に検証済みの上流イメージ digest を渡し、Hardened Container の ENTRYPOINT と非 root を維持する。
- `mise run check` と関連テストを実行する。ビルドや配置に関わる変更は `mise run images` と実 Proxy の smoke test で検証する。検査は Trivy と Ruff の既存機能を優先し、重複する依存を増やさない。
- 検査対象コード・秘密・結果を外部 SaaS に送信しない。依存取得と Trivy DB 更新のみ事前実施する。CI / Dependabot は GitHub を使用する明示的例外。本番資格情報は AI エージェントの開発環境へ付与しない。
- Lock と API 生成物を Git 管理し、更新は差分を確認する。実行できなかったテストは未実施と記録する。対象外機能を増やすより、必要な安全策に限定する。
