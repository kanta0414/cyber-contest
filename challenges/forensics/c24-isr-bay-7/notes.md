- overlay.worker.js は obfuscator.io 系の難読化。文字列プール(_0xbdf2 配列)は標準と文字順を入れ替えたBase64([a-zA-Z]が逆順)で符号化。
  work/strings.json に復号済み文字列一覧(137件)。
- 手がかり: "overlay-exfil/v1" というプロトコル名、"st0601-klv"/"klv-overlay/3"(メタデータの意味づけ)、
  "svc-overlay uplink-integrity patch (latent; do not ship)" というコメント、
  "package transform (all-or-nothing): body = sealed ^ AES-128-CTR(k2, ctr 0), tail = k2 ^ SHA-256(body)[0:16]"、
  HKDF(SHA-256) → AES-GCM / AES-CTR、additionalData・tagLength・session・timeWindow・calStamp・carrier・chaff・winnow・grid・CAL。
  "IR: keep boxes with nothing warm under them"(問題文の「冷えた床を漂う追跡枠」と対応)。
- 推測: 正規のメタデータ(トラック座標)の下位ビット、または hidden canvas の CAL(cal.png) 画像を「鍵の運び役」(carrier)にして、
  HKDFでセッション鍵を導出 → 正規データに重ね書き(XOR/CTR)した隠しチャネルでFlagを運んでいる。websocket(/ws, /video)の
  実メッセージを録って、worker のロジック(buildFp・_0x41a2b6=HKDF鍵導出・_0xac434c=AES-CTRラップ・_0x38c363=組み立て)を
  Python で再実装する必要がある。node でのJS実行は許可されず(自動実行のブロック)、静的な手読みでロジックを追う必要あり。
- 次の一手: ① /ws に接続して生メッセージ(JSON: id, x, y, ts等)と session/calStamp を記録 → ②
  overlay.worker.js の difference(`^(~mask)`等のビット演算)を手で追って x/y の下位ビットに忍ばせた値を抽出 → ③ HKDF鍵導出を
  Python(cryptography)で再現し、AES-GCM/CTRで復号。時間がかかるため一旦 stuck。

## sub-c24 (12:55-)
- worker を Python で静的に難読化解除(JSは実行していない)。隠しルーチン:
  - key = HKDF-SHA256(ikm = buildFp"3fa9c7e14b8d02f6e5a1c93b7d4e0682" + session + str(ts) + calStamp, salt "st0601-klv", info "overlay-exfil/v1", 32B)
  - AES-256-GCM(aad = session+str(ts))、その後 all-or-nothing 変換 body=AES-128-CTR(k2,ctr0,sealed), tail=k2^SHA256(body)[:16]
  - 1箱=1バイト: seq=バイト位置, 上位4bit = x&15, 下位4bit = y&15
- calStamp = b7e2c05139a4f8d6 (assets/cal.png の CAL 行を目視)
- /ws バイナリ: 'K' 01 count, record(id,type,len,val)。type 01=track(seq u16, ts u32, x u16, y u16), e0=IV 12B, f0=全長(64), f1=映像フレーム番号。
  /video: 'V' 01 frame(u16) + JPEG(320x180)。grid は 640x360 なので座標は 1/2。
- 選別: 箱の下の画素が全部冷たい(max<140)ものだけ採用。100秒では 64 中 52 しか集まらない(冷たい箱は約2秒に1組) -> 同一接続で480秒記録 (solve.py REMOTE)。
- 13:08 解けた: 480秒記録で 64/64 バイト回収(値の食い違いなし)、GCM タグ検証 OK。保存済み記録から solve.py (引数なし) で再現確認。
