# Seedvarin 実行版のライセンスと第三者通知

Seedvarin本体は同梱の [MIT License](LICENSE) で提供します。依存パッケージとベースイメージにはそれぞれのライセンスが適用されます。

- **Frontend** — 本番JavaScriptに組み込む `openapi-fetch` 0.15.2の[MITライセンス原文](licenses/openapi-fetch-0.15.2.txt)。依存する `openapi-typescript-helpers` はTypeScriptの型定義として使われます。
- **Gateway** — `images.json` の `gatewayProxy` がBareAppProxyのソースリビジョンと入力イメージを示します。gateway内の `/app/build/licenses/bare-app-proxy.txt` に本体のMITライセンス、同ディレクトリにvendored h2・PingoraとRust依存のライセンス・通知・索引が含まれます。
- **Backend** — 固定の Hardened Container Base Images for Azure App Service Python に由来するランチャー、preloadの[MITライセンス原文](licenses/hardened-container-base-images.txt)。対象ソースはコミット `3a10ffb3121da07e0182e440e2bccbf1c1bc08cf`。Pythonパッケージのライセンス・通知・メタデータはbackendの `/opt/venv/lib/python3.13/site-packages/*.dist-info/` に含まれます。
- **OSパッケージ** — 両イメージの `/usr/share/licenses/` にAmazon Linuxの同梱パッケージのライセンスがあります。付属文書はパッケージによって `/usr/share/doc/` にも配置されます。
