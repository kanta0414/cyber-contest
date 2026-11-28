---
name: triage
description: challenges/ 以下の全問題を読み、ジャンル・配点・推定難易度・担当（Claude セッション）の優先度表を docs/TRIAGE.md に作る。開始直後と状況が変わったときに使う。
---
0. 全問に `work/recon.txt` があれば recon は再実行しない（人間が取り込み直後に実行済み）。無い問題があるときだけ `~/ctf/.venv/bin/python -I tools/recon.py --all -q` を実行する（12問で約40秒。LLM を使わない初手偵察）。フラグ候補が出た問題は「検証だけ」の最優先に置く。board で人間が submitted ok にした問題（速攻レーンで正解済み）は除く。
1. `challenges/*/*/README.md` と各 `work/recon.txt` の先頭をすべて読み、配点・フラグ形式・添付の有無を把握する（解き始めない）。
2. 各問題について 推定難易度(1-5)・推定所要時間・定番パターン名 を1行で見積もる。
3. 「配点 ÷ 推定所要時間」の高い順に並べ、docs/PLAN.md §3.1 の初期割り当て（S1: web+crypto+misc / S2: network+programming+osint / S3: pwn+forensics、S4 があれば crypto+misc を S1 から移す）で割り振る。実際の問題の重さを見て偏っていれば、理由を添えて組み替えを提案する。
4. docs/TRIAGE.md に表で書く（担当状態の正本は board.tsv。ここは優先度表）: | 問題 | ジャンル | 配点 | 難易度 | 担当 | 状態(未着手/進行中/解決/保留) | flag |
5. `tools/board.sh show` で現在の担当・フラグを確認し、既存の TRIAGE.md があれば状態列と flag 列を保持して更新する。
