---
name: solve
description: 指定された問題ディレクトリを AGENTS.md の手順で解き、flag.txt と notes.md を残す。引数は challenges/<genre>/<name>。
---
対象: $ARGUMENTS

1. まず `work/recon.md` を読む（なければ `tools/recon.sh <対象>` を実行）。そのうえで README.md, notes.md（前任者の記録）, files/ を確認する。recon で済んでいる file/strings/binwalk 等を繰り返さない。
   - recon の「フラグ形式の直接ヒット」に候補があれば、それが正しいかを最初に検証する。
2. ジャンルに対応するサブエージェント（crypto / forensics / web / rev）があれば、並列で調べたい観点を委任する。
3. AGENTS.md の「解き方の手順」に従う。接続が必要なら scope.txt に入っているか先に確認する。
4. 解けたら flag.txt を書き、docs/BOARD.md の該当行を「解決」に更新する。
5. 10分進展がなければ notes.md に「現状・試したこと・次の仮説」をまとめて止まる。
