---
name: solve
description: 指定された問題ディレクトリを AGENTS.md の手順で解き、flag.txt と notes.md を残す。引数は challenges/<genre>/<name>。
---
対象: $ARGUMENTS

0. `tools/board.sh claim <genre/name> <自分のセッション名>` を実行する。NG なら別の問題を選ぶ。
1. `~/ctf/.venv/bin/python -I tools/recon.py $ARGUMENTS` を実行し（済んでいれば work/recon.txt を読む）、README.md, notes.md（前任者の記録）, files/ を確認する。recon にフラグ候補があれば、再現手順を solve.py にして確かめるところから始める。
2. ジャンルに対応するサブエージェント（crypto / forensics / network / web / rev / osint。pwn は rev、programming・misc は内容に近いものを使う）があれば、並列で調べたい観点を委任する。
3. AGENTS.md の「解き方の手順」に従う。接続が必要なら scope.txt に入っているか先に確認する。
4. 解けたら flag.txt を書き、`tools/board.sh done <genre/name> <名前>` を実行して、ほかのCTFセッションに SendMessage で1行通知する。
5. 10分進展がなければ notes.md に「現状・試したこと・次の仮説」をまとめ、`tools/board.sh stuck <genre/name> <名前> "<要約>"` を実行して止まる。
