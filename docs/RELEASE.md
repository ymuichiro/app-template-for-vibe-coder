# Seedvarin 実行版の導入

`v0.1.2` は実行版アーカイブの包装更新です。導入手順、参照構成、ライセンス通知を追加しました。内包するbackendとgatewayのOCIイメージは Seedvarin v0.1.1 とバイト単位で同一であり、`images.json` には内包イメージの版 `0.1.1` が記録されています。

このアーカイブには Linux amd64 向けの backend と gateway の OCI イメージが入っています。アプリをビルドせずに Docker Engine と Docker Compose で導入できます。配置前にネイティブの Linux amd64 環境で Landlock を検証してください。Docker Desktop の arm64 ホストで amd64 をエミュレートした検査では、Landlock によるファイル読み取り制限は有効になりませんでした。 現行の正式OCIではネイティブ Linux amd64 での実効性確認が残っています。実環境のManaged Identity、Key Vault、IdP、外向き通信制限も配置先で検証してください。

## 検算とロード

公開された外側アーカイブの SHA-256 とリリースタグのコミットを照合してから、空のディレクトリへ展開します。以下ではアーカイブをカレントディレクトリに置きます。

```bash
archive=seedvarin-release.tar.gz
mkdir seedvarin
tar -xzf "$archive" -C seedvarin
cd seedvarin
sha256sum -c SHA256SUMS
docker load --input backend-linux-amd64.oci.tar
docker load --input gateway-linux-amd64.oci.tar
```

macOSで検算する場合は `shasum -a 256 -c SHA256SUMS` を使います。ロードされた名前とハッシュを `images.json` で確認します。Python 3がある場合は、参照用Composeに使うロード済みのタグを次の方法で設定できます。

```bash
export APP_BACKEND_IMAGE="$(python3 -c 'import json; print(json.load(open("images.json"))["images"]["backend"]["image"])')"
export APP_PROXY_IMAGE="$(python3 -c 'import json; print(json.load(open("images.json"))["images"]["gateway"]["image"])')"
docker image inspect --format '{{.Os}}/{{.Architecture}} {{.Config.User}}' "$APP_BACKEND_IMAGE" "$APP_PROXY_IMAGE"
```

両イメージは `linux/amd64 10001:10001` と表示されます。タグによる取り違えを防ぐため、`docker image inspect --format '{{.Id}}'` の値も確認します。Dockerのイメージストアによって、`images.json` の `imageIndexDigest` または `configDigest` と一致します。

## 配置

同梱の `compose.yaml` と `proxy/production.toml` は、信頼済みのHTTPS終端、OIDC、認証付きRedis、Azure Managed IdentityとKey Vaultが既にある環境の参照構成です。

1. `proxy/production.toml` の `server.public_origin` と `auth.session.issuer` を同じ実際のHTTPS originに変更します。そのoriginの `/auth/callback` をOIDCのConfidential Clientに登録します。gatewayのループバックポートには信頼済みHTTPS終端だけを接続し、backendポートは公開しません。
2. backendに `KEY_VAULT_URL` を設定し、Managed Identityに `backend-service-secret` の取得権限を与えます。ユーザー割り当てManaged Identityを使う場合は、backendの環境に `AZURE_CLIENT_ID` を渡します。gatewayの `BACKEND_SERVICE_SECRET` には、Key Vaultに登録したものと同じ32文字以上の可視ASCII値を既存のシークレット管理から渡します。
3. gatewayへ `REDIS_URL`、`OIDC_ISSUER`、`OIDC_CLIENT_ID`、`OIDC_CLIENT_SECRET`、`SESSION_SIGNING_KEY`、`REFRESH_ENCRYPTION_KEY`、`CSRF_SECRET` を渡します。最後の3つは独立したランダムな32バイトをBase64で表した値です。既存セッションを引き継ぐときは同じRedis、キー接頭辞、セッション・更新・CSRFの各鍵を使います。設定ファイルやアーカイブへ秘密値を記録しません。
4. 配置先のネットワークポリシーで外向き通信を制限します。参照Composeのbridgeは通信先の許可リストを実装しません。

```bash
docker compose config --quiet
docker compose up -d --pull never
docker compose ps
docker compose exec -T backend /usr/bin/python3 -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2).status)'
```

backendのヘルスチェックで200、gatewayの実際のHTTPS originの `/health/ready` で200、匿名の `/api/me` で401を確認します。最後に認証してプロフィールが返ることを確認します。終了時は `docker compose stop` を使います。

[ライセンスと第三者通知](THIRD_PARTY_NOTICES.md)
