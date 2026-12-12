- /import の XML パーサが file:// の外部実体参照を許す(XXE)。/app/app.py を読み、vault.ini → 鍵ファイル・暗号化トークンの在処を特定。
  鍵と暗号文をXXEで読み出し、ローカルで AES-256-GCM 復号(AAD=key_id)してサービストークン=フラグを得た。solve.py で再現可能。確信度: 高
