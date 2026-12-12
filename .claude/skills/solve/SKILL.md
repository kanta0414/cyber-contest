---
name: solve
description: 指定された問題ディレクトリを AGENTS.md の手順で解き、flag.txt と notes.md を残す。引数は challenges/<genre>/<name>。
---
対象: $ARGUMENTS

0. 親（司令塔）が claim 済みと指示にあるなら、そのまま始める（board 名は指示のもの。claim し直さない）。単独で解くときは `tools/board.sh claim <genre/name> <自分のセッション名>` を実行し、NG なら別の問題を選ぶ。
1. `~/ctf/.venv/bin/python -I tools/recon.py $ARGUMENTS` を実行し（済んでいれば work/recon.txt を読む）、README.md, notes.md（前任者の記録）, files/ を確認する。recon にフラグ候補があれば、再現手順を solve.py にして確かめるところから始める。
2. **30点問題だけ**: ジャンルに対応するサブエージェント（crypto / forensics / network / web / rev / pwn / osint / programming。misc は内容に近いもの）に、並列で調べたい観点を委任してよい。10・20点は委任せず自分で解く。自分がサブエージェント（ワーカー）なら委任しない。
3. AGENTS.md の「解き方」（全文は docs/OPS.md §6）に従う。接続が必要なら scope.txt に入っているか先に確認する。
4. 解けたら flag.txt を書き、`tools/board.sh done <genre/name> <名前>` を実行する（ほかのセッションへの一斉通知はしない。board に出る）。
5. 進展がなければ（区切りは指示されたツール回数の予算。単独なら10〜15分）notes.md に「現状・試したこと・次の仮説」をまとめ、`tools/board.sh stuck <genre/name> <名前> "<要約>"` を実行して止まる。人間の手が要るなら `tools/board.sh ask` を使い、待つ間は別の問題へ。
6. 最後に「フラグ / 根拠 / 確信度」の3行を報告してターンを終える。ワーカーはここで終わり（2問目に進まない）。単独のセッション（tmux の予備運用）なら人間が /clear して「S<n> 続行」と送り、recon の候補を確かめただけの軽い問題に限り続けて次に進んでよい。
