# 過去問・writeup での練習結果（11/28）

解いてから答え合わせをした。ここに書いた問題・答えは公開済みのもの（公式の過去問ページ、終了後の writeup）だけ。

## 結果
| 出典 | 問題 | 分野 | 結果 | かかった時間 / 使った道具 | 学び |
|---|---|---|---|---|---|
| 公式例題 | 灯台下暗し | Web | ✅ | recon 自動 | HTML コメントを逆順 |
| 公式例題 | 外部へ接続してみた？ | Network | ✅ | recon 自動 | DNS クエリ名に 16 進 |
| 公式例題 | ヴィジュネル暗号 | Crypto | ✅ | classic.py 自動 | 既知平文 FLAG{ から鍵の先頭 → 辞書で LEMON |
| 公式例題 | フィボナッチ数 | Programming | ✅ | 1 分 | sympy.isprime |
| 公式例題 | ノートパソコンのジーニー | Pwn | ✅ | recon 自動 | Windows exe の strings |
| 公式例題 | かわいい犬の写真 | Forensics | ✅ | recon 自動 | jpg に偽装した zip、隠し属性ファイル |
| 公式例題 | レオナルドダヴィンチの秘密 | Misc | ✅（再試行） | lsb.py | LSB 平均が 0 でも先頭だけに埋め込み。3 枚に分割 |
| 公式例題 | フライトトラッキング | OSINT | △ | 画像から羽田 T3 → チャンギまで | 便名は公開フライト DB の検索が必要（WebSearch / ブラウザ） |
| 公式過去問 | 三角の綻び | Programming | ✅ | gcc で修正版を実行 | %3→%2、ループ境界、「n 行目」は 1 始まり |
| 公式過去問 | 怪しい名前解決 | Network | ✅ | 手作業 3 分 → recon 自動化済み | exfil.<base32> を順に連結 |
| 公式過去問 | 二重の格子 | Crypto | ✅（大小文字注意） | classic.py 自動 | 外側ヴィジュネル CRYPTO → KEY IS MONARCHY → Playfair。正解は小文字 `flag{queenvictoria}` |
| 公式過去問 | 刻まれし証 | Forensics | ✅ | strings → base64 | SQLite の削除済みレコード（free page） |
| 2025 writeup | 暗算でもできるけど？ | Programming | ✅ | 1 分 | C の整数除算で k=1000。素数の 68 番目 + 314 番目 |
| 2025 writeup | loop in loop | Programming | ✅ | 1 分 | RIPEMD-160 は pycryptodome（hashlib は OpenSSL で無効なことがある） |
| 2025 writeup | 頭が肝心です | Network | ❌→理解 | mailhops.py を作成 | **問題文を要約で読んで失敗**。正解は「IP が書かれた Received を下から数えて 2 番目」 |
| 2025 writeup | エンコード方法は一つじゃない | Crypto | ✅ | 手作業 → autodecode 自動化済み | HTML 実体参照 + base64 + hex を連結・順序入れ替え |
| 2025 writeup | Equation of ECC | Crypto | ✅ | 総当たり | p=127 程度なら k を 1 から足していけば一瞬 |
| 2025 writeup | Windowsで解きましょう | Misc | ✅ | バッチを読む | `%%n` はループ変数。ADS（`:TrueFlag`）の印 |
| 2024 writeup | String Obfuscation | Misc | ✅ | 1 分 | chr() 列 |
| 2024 writeup | Where Is the Legit Flag? | Misc | ✅ | exec を実行せず展開して読む | 囮の `flog{}`。zlib+base64 の中のコードを読む |
| 2024 writeup | Logistic Map | Programming | ✅（桁注意） | 1 分 | 正解は `flag{0.8112735}`（小数 7 桁で切る）。**出力桁の指定を必ず確認** |

集計: 21 問中 19 問正解、1 問は途中まで（OSINT）、1 問は問題文の読み違い。

## 当日に効く学び（AGENTS.md / エージェントに反映済みのものを含む）
1. **問題文は要約せず全文を読む**。「何番目」「何桁」「大文字小文字」「区切り文字」が答えを決める（頭が肝心です、Logistic Map、二重の格子）
2. 初手は `tools/recon.py`。例題・過去問 12 問中 11 問はこれだけで候補が出た
3. 古典暗号は `tools/classic.py`、エンコードは `tools/autodecode.py`、メールは `tools/mailhops.py`、画像 LSB は `tools/lsb.py`
4. 配布コードは実行せず読む（Legit Flag の exec、バッチ、exe）。ソースが配られた Programming 問題は work/ に写して直して動かす
5. 答えが平文の単語のときは、問題文の形式例に合わせて大文字小文字を決める。迷ったら候補を 2 つ書き、人間が 1 つずつ提出する
6. 本大会の配点は 10/20/30 点で、例題・過去問は初級中心。1 問に 10 分以上かかったら stuck にして次へ

## 出典
- 公式例題: https://c.contest2627.mod.go.jp/example/
- 公式過去問: https://www.mod.go.jp/j/approach/defense/cyber/c_contest/previous_exam.html
- 2025 writeup: https://qiita.com/sa_hm490/items/5c63cb353b0497d773d0
- 2024 writeup: https://qiita.com/oboboo/items/634a4841afaa7452675d
