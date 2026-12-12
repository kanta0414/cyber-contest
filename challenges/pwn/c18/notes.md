
## S4 (13:10) 途中。重要な解析結果
- 保護整定値ストア 0x20080000 の配置:
  - idx 0x00-0x1f: デバイス情報文字列 "PR-2100 FW2.1 OC50/51"（ログイン不要で読める。リモートで確認済み）
  - idx 0x20-0x3f: **FLAG**（boot で flash 0x1504 からコピー。boot ループ 0x3e8-0x3f6: dest = 0x20080000 + (i+0x20)）
- SVC #0 ハンドラ @0x200: service id は r2。
  - id 2 = setting 読み出し: `cmp idx,0xff; bhi reject` / `cmp idx,0x1f; bls allow` /
    else `ldr [0x20000004]; cmp,2; bls reject`（idx>=0x20 は グローバル 0x20000004 > 2 が必要）
  - → **flag(idx0x20-0x3f) を読むには 0x20000004（アンロックレベル）を 3 以上にする**
- 未解決: アンロック方法。候補:
  1. login（challenge-response, svc id 1 @0x930 が応答計算）。秘密は fw 末尾4バイト(0x1600, 接続毎ランダム)
  2. setcfg <hex> のオーバーフローで グローバル 0x20000004 を書く（stack canary あり＝STACK INTEGRITY FAULT なので戻りアドレス上書きは不可。グローバル隣接を狙う）
- login 応答計算 @0x930: svc id1 → r0 の nibble を 0x62/0x60/0x63/0x41/0x1f3 等に加算して8文字応答を作る。要継続解析
- setcfg ハンドラ(@0x840 付近の config 書き込みループ)と login ハンドラの精読が次の一手
- disasm: work/disasm.txt。読み出しテストスクリプトは会話ログ参照

## main-rev (解決, 14:xx)  FLAG{r3lay_pr1v_esc_via_r0p}
- login の応答 = KEY(0x5a6b7c8d, fw内固定定数) ^ challenge を 8hex big-endian で送るだけ
  (秘密 0x1600 は RNG シードで challenge を作るのみ。応答は定数 KEY のみに依存=offline計算可)。
  login 成功で level(*0x20000004)=1 → setcfg 解禁。
- SVC id2 setting 読み出しは idx>=0x20 に level>=3 必要。level を 3 にする方法:
  - diag <n> <hex> は 64B スタックバッファを n(<=0x80) バイト echo する OOB read。
    出力の byte[64:68] = スタックカナリア(*0x20000010, 接続毎ランダム)。これで canary をリーク。
  - setcfg <hex> は FUN_000009ac で 32B スタックバッファへ hex をコピー(canary 付き BOF)。
    payload: [0:32]ダミー [32:36]canary [40:44]saved r4 [44:48]saved r5 [48:52]saved lr。
  - 肝: console ループ(FUN_00000fb4)は piVar2 を r4 に 0xfd6 で一度だけロードし(ループ先頭 0xfd8)
    毎コマンド *(r4+8)++ を実行(0xfe8, カウンタ)。setcfg の `pop {r4,r5,pc}` で saved r4 を
    **0x1ffffffc** に書き換えると r4+8 = 0x20000004(=level)。返り先 saved lr=0x11d9 で sp 無傷で
    ループへ復帰。以後コマンドを打つ度に level がインクリメント → 数回で level>=3。
    (ROP 不要。flag の文字列は r0p だが r4 エイリアスで達成)
- 手順: diag でcanaryリーク → login → setcfg(BOF) → ダミーコマンド数回で level>=3 → setting 20..3f 読出。
- solve.py で再現。接続毎に challenge/canary は変わるが実行時に取得するので毎回成功。
