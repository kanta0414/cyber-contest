---
name: triage
description: challenges/ 以下の全問題を読み、ジャンル・配点・推定難易度・担当（Claude セッション）の優先度表を docs/TRIAGE.md に作る。開始直後と状況が変わったときに使う。
---
0. `~/ctf/.venv/bin/python -I tools/recon.py --all -q` を実行する（12問で約40秒。LLM を使わない初手偵察）。フラグ候補が出た問題は「検証だけ」の最優先に置く。
1. `challenges/*/*/README.md` と各 `work/recon.txt` の先頭をすべて読み、配点・フラグ形式・添付の有無を把握する（解き始めない）。
2. 各問題について 推定難易度(1-5)・推定所要時間・定番パターン名 を1行で見積もる。
3. 「配点 ÷ 推定所要時間」の高い順に並べ、並列で動かす Claude セッション（3〜4本、例: web+network / crypto+programming / forensics+misc+osint / pwn）に割り振る。1セッションに重い問題が偏らないようにする。
4. docs/TRIAGE.md に表で書く（担当状態の正本は board.tsv。ここは優先度表）: | 問題 | ジャンル | 配点 | 難易度 | 担当 | 状態(未着手/進行中/解決/保留) | flag |
5. `tools/board.sh show` で現在の担当・フラグを確認し、既存の TRIAGE.md があれば状態列と flag 列を保持して更新する。
