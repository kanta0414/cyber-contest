@AGENTS.md

## 概要
CTF（U-25 サイバーコンテスト向け）を Claude Code の複数セッションで解くための自動エージェント一式。
司令塔（`/dispatch`）が問題をワーカーに割り当て、ワーカーは `/solve` で1問ずつ解き、共有ボード（`board.tsv`）で状態を共有する。
2026-11-29 の大会で使用済み。結果は `challenges/`、振り返りは `docs/RETRO.md`、次回の設計は `docs/DESIGN-v5.md`。

## 言語・フレームワーク
- Bash（tools/*.sh）、Python 3（tools/*.py、各問題の solve.py）、JavaScript（tools/ctfd-export.js：ブラウザのコンソールで実行）、Java（Ghidra のヘッドレススクリプト）
- Claude Code の設定一式：`.claude/agents/`（ジャンル別サブエージェント）、`.claude/skills/`（dispatch / solve / triage）、`.claude/hooks/scope_guard.py`、`.claude/settings.json`
- 実行環境は Kali Linux（rolling, amd64）が前提

## 構成
- `AGENTS.md` 作業規約の核（全セッションが読む）
- `docs/` 運用 `OPS.md`、大会規則 `RULES.md`、設計 `DESIGN*.md`、当日手順 `RUNBOOK.md`、計画 `PLAN.md`、振り返り `RETRO.md`
- `tools/` recon・デコード・サンドボックス・ボード・CTFd 取り込み・tmux 起動などの補助スクリプト
- `challenges/<genre>/<name>/` 問題ごと：README.md（問題文）、solve.py、notes.md、flag.txt。`files/`（配布物）と `work/` は .gitignore で除外
- `notes/` 過去問メモ・練習問題
- `scope.txt` 通信してよいホスト（人間が編集）／`reference.txt` WebFetch で読むだけ許可する参照サイト

## セットアップ
```bash
bash tools/setup.sh          # apt で CTF ツール一式を入れる（sudo が要る）
bash tools/check.sh          # ツールの有無を一覧
```
- Python は `~/ctf/.venv/bin/python -I` を使う（setup.sh は無ければ `.venv` を作る）。venv の作り方の正本は 要確認
- Claude Code の認証は `claude` のログインで行う。API キーを環境変数で渡す運用はしていない（要確認）

## 実行・テストのコマンド
```bash
bash tools/preflight.sh            # 本番前の総合セルフチェック（テスト相当。--quick で軽量版）
bash tools/tmux-start.sh           # tmux に Claude セッションを並べて起動
bash tools/board.sh                # 共有ボードの表示・更新
~/ctf/.venv/bin/python -I tools/recon.py challenges/<genre>/<name>   # 初手の recon
bash tools/sandbox.sh -C <work> ./<bin>                              # 配布バイナリはこれ経由で実行
```
- Claude Code 内では `/triage`（一覧化）、`/solve <問題ディレクトリ>`（1問を解く）、`/dispatch`（司令塔）
- 単体テストの仕組みは無い（preflight.sh がそれに当たる）。要確認

## Claude Code 固有
- ジャンル別サブエージェント（crypto / forensics / network / web / rev / pwn / osint / programming、検証役の verifier）が `.claude/agents/` にある。調査の並列化に使う。
- 通信系コマンドは `.claude/hooks/scope_guard.py` が `scope.txt` と照合する。ブロックされたら回避せず人間に確認する。

## push 計画のルール（大会外の開発時）
- 大会中は commit / push しない（AGENTS.md の絶対ルールが優先）
- 作業開始時に、終了予定時刻と「どの状態になったら push するか」を人間と決める
- push は毎回、変更内容（`git diff --stat` と要点）を見せて人間の確認を取ってから
- 終了予定時刻があれば、その10分前に push するか確認する
- 作業ブランチに push して main へ PR を出す。main に直接 push しない
- push 前に機密（API キー・トークン・SSH 鍵・`.env`）と、配布ファイル・大きなファイルが入っていないか確認する
