# 防衛省サイバーコンテスト U-25 学生大会 — 環境・AI運用設計

> 本番: **2026-11-29（日）** オンライン・クイズ形式CTF（個人戦想定）
> ⚠️ 生成AI・AIエージェント・自動提出の可否は**未確認**。当日までに公式ルール（募集要項・注意事項）を必ず読み、`docs/RULES.md` に原文を貼って本設計を合わせること。AIが禁止なら第3〜5章は使わず、第2章（ツール環境）とテンプレだけで戦う。

---

## 0. 勝ち筋

クイズ形式CTFは「難問1つ」より**全問題を素早く広く取る**ゲーム。過去の一般大会ではAIで全自動に近い解き方をした上位層が満点付近に固まった、という報告がある。差がつくのは次の3点。

1. **トリアージ速度** — 開始直後に全問を取り込み、配点・ジャンル・難易度で並べて並列に流す
2. **並列度** — Claude Code と Codex を別問題に同時に当てる（人間は指揮と検証に回る）
3. **誤答・ヒントの抑制** — フラグは必ずローカル再現で検証してから人間が提出。ヒント減点があるならヒントは最後の手段

## 1. 全体構成

```
┌────────────── 自分のPC ──────────────┐
│  ブラウザ（スコアサーバー：人間のみ操作） │
│                                       │
│  Linux 作業環境（WSL2 / Ubuntu VM）     │
│   ├─ cyber-contest/  ← このリポジトリ   │
│   ├─ tmux: [claude] [codex] [shell]    │
│   └─ Docker: ctf-toolbox コンテナ       │
└───────────────────────────────────────┘
```

- **ローカル実行が前提**。クラウドのサンドボックスは外部ホストへの通信が制限され、問題サーバーに届かないことがある。
- スコアサーバー（ログイン・提出）は**人間がブラウザで操作**。AIには触らせない（誤答・規約違反・攻撃と誤認されるリスク回避）。
- 問題ファイルは `challenges/<genre>/<name>/files/` に置き、AIはそこだけで作業する。

## 2. ツール環境

### 2.1 ベース
- Ubuntu 24.04（WSL2 推奨。Mac なら OrbStack/UTM の Ubuntu）
- tmux, git, Docker, Python 3.12 + uv, Node.js 22
- Claude Code（`npm i -g @anthropic-ai/claude-code`）、Codex CLI（`npm i -g @openai/codex`）

### 2.2 ジャンル別ツール（`tools/setup.sh` で一括導入）

| ジャンル | ツール |
|---|---|
| 共通 | CyberChef（ローカル版）, file, xxd, binwalk, strings, exiftool, jq |
| Crypto | pycryptodome, gmpy2, sympy, RsaCtfTool, SageMath（Docker）, hashcat, john |
| Forensics / Steg | Wireshark/tshark, volatility3, foremost, steghide, zsteg, stegseek, pngcheck, sleuthkit, 7z |
| Web | Burp Suite Community, curl, httpie, ffuf, sqlmap※, jwt_tool |
| Rev / Pwn | Ghidra, radare2, gdb + pwndbg, pwntools, checksec, ltrace/strace, uncompyle/pycdc, dnSpy相当(ILSpy) |
| Network | tshark, nmap※, scapy |
| Programming / Misc | Python, z3-solver, OCR(tesseract), QR(zbarimg) |

※ **問題で明示的に許可された対象にのみ**使う。スキャン系は運営サーバーへの攻撃と見なされうるので、AIには既定で禁止（`.claude/settings.json` で確認を要求）。

### 2.3 事前準備チェック
- [ ] `tools/setup.sh` 実行 → `tools/check.sh` で全ツールが動くか確認
- [ ] Claude Code / Codex にログイン済み、レート上限・プランを確認
- [ ] 過去問（防衛省サイバーコンテスト 2023〜2026 の公開writeup）で通し練習を1回
- [ ] 回線・電源・予備PC（またはスマホテザリング）

## 3. Claude Code の運用設計

### 3.1 役割
**司令塔 + メインソルバー**。トリアージ、難問、複数ファイルの解析を担当。

### 3.2 設定ファイル（本リポジトリに同梱）

| ファイル | 内容 |
|---|---|
| `CLAUDE.md` | 共通ルールは `AGENTS.md` を読み込み + Claude固有の指示 |
| `AGENTS.md` | Claude/Codex 共通の作業規約（スコープ、フラグ検証、記録方法） |
| `.claude/settings.json` | 権限：解析系コマンドは自動許可、ネットワーク攻撃系・破壊系は確認/拒否。スコープガードhook |
| `.claude/hooks/scope_guard.py` | `scope.txt` にないホストへの通信コマンドをブロック |
| `.claude/agents/*.md` | ジャンル別サブエージェント（crypto / forensics / web / rev） |
| `.claude/skills/triage/` | 問題一覧→優先度表を作るスキル |
| `.claude/skills/solve/` | 1問を「理解→仮説→検証→フラグ確認→記録」で解くスキル |

### 3.3 使い方（本番）
```bash
cd cyber-contest
tools/new-chal.sh crypto easy-rsa          # 問題ディレクトリ作成
# 問題文を challenges/crypto/easy-rsa/README.md に貼り、添付を files/ へ
claude                                     # 起動
> /solve challenges/crypto/easy-rsa
```
- 1問1セッション。詰まったら `/clear` して別アプローチの指示で再開（文脈汚染を避ける）
- 簡単な問題は `claude -p "/solve challenges/misc/xxx"` で非対話に投げて並列化
- 重い問題は Opus 系・高 effort、簡単な問題は軽量モデルで速度優先

## 4. Codex の運用設計

### 4.1 役割
**並列ソルバー + セカンドオピニオン**。Claude と別の問題を解く。Claude が詰まった問題を独立に解かせ、答えが一致すれば信頼度が上がる。

### 4.2 設定
- `AGENTS.md` をリポジトリ直下に置く（Codex はこれを自動で読む）
- `~/.codex/config.toml` に `ctf` プロファイル（`docs/codex-config.example.toml` 参照）
  - `sandbox_mode = "workspace-write"`、問題サーバー接続が要る問題だけ `network_access = true`
  - `approval_policy = "on-request"`
- 非対話実行: `codex exec -p ctf "challenges/web/login の README.md を読んで AGENTS.md の手順で解け"`

## 5. 当日の運用フロー

| 時間 | 人間 | Claude Code | Codex |
|---|---|---|---|
| 開始〜10分 | 全問の問題文・添付を取り込み（`new-chal.sh`） | `/triage` で優先度表を作成 | 待機 |
| 〜前半 | 低配点・定番問題を両AIへ配分、フラグ検証・提出 | 高配点/重め問題を順に `/solve` | 低〜中配点問題を `codex exec` で連続処理 |
| 中盤 | 未解決一覧を更新、詰まり問題をもう一方のAIへ交換 | 交換された問題を別アプローチで | 同左 |
| 終盤30分 | ヒント使用の損得判断、未提出フラグの最終確認 | 残り問題のブルートフォース・総当たり系 | 同左 |

**運用ルール**
- 提出は人間だけ。フラグは `flag.txt` に保存し、`notes.md` に根拠（再現コマンド）を必ず残す
- 同じ問題に10分進展がなければ担当AIを交代
- 開催時間中は解法・問題内容を外部（SNS・公開リポジトリ）に出さない。リポジトリは **private** のまま
- `scope.txt` に問題文で指定された接続先だけを書く。スコアサーバーは書かない

## 6. 通し練習の結果（11/28, クラウド環境）
`tools/make-practice.py` で作った5問（crypto×2, forensics, rev, misc）を `/triage` → solve の流れで解き、**5問すべて正解と一致**。
- `xxd` が未導入だった → setup.sh / check.sh に追加
- pyc は作成元の Python バージョンで読む必要がある → rev エージェントに注意書き
- 多重エンコードの総当たりを `tools/autodecode.py` として汎用化
- `.claude/settings.json` の `rm -rf` 禁止が実際に効くことを確認
- Codex は未ログインのため未検証 → PC で `codex login` 後に `codex exec -p ctf` を1問試す
- 解法例は `notes/practice/*.py`。再練習は `python3 tools/make-practice.py`（毎回別のフラグ・鍵で生成）

## 6.5 高速化ツール（11/29 早朝に追加）
AI を呼ぶ前に機械的に済ませられることを先に片付け、AI の往復回数を減らす。

| コマンド | 内容 |
|---|---|
| `tools/recon.sh <問題>...` | file / strings / xxd / binwalk / exiftool / 種類別（png・jpeg・zip・pcap・ELF）の下調べ＋フラグ直接検索＋quickwins を `work/recon.md` に書く。通信なし、5問で0.5秒 |
| `tools/quickwins.py <問題>` | 単一・繰り返し鍵XOR（フラグ接頭辞を既知平文に）、RSA（小さいe・nが素数・p,q同梱）を数秒で試す |
| `tools/flaggrep.sh <dir>` | 生バイト・UTF-16・gzip/zip内からフラグ形式を検索 |
| `tools/run-all.sh -n 3 -a both` | 未解決の全問に recon → `claude -p "/solve"` / `codex exec` を並列実行。ログは `work/agent-*.log` |
| `tools/status.sh` | 全問の 解決/進行中/未着手 とフラグを一覧 |

- フラグ形式が `flag{...}` 以外なら、最初に `export FLAG_PREFIX=XXXX`（例: `export FLAG_PREFIX=MOD`）。全ツールが従う。
- `/solve` は最初に `work/recon.md` を読むように変更済み。
- 練習5問（seed 7）では、**AIを使わず recon だけで4問**（RSA小e・XOR・png末尾zip・多重エンコード）のフラグ候補が出た。残る rev（pyc）だけ AI に回せばよい。

**本番の流れ（推奨）**
1. 全問を `new-chal.sh` で取り込む → `export FLAG_PREFIX=...` → `tools/recon.sh challenges/*/*/`
2. `grep -A3 -E '直接ヒット|quickwins|多重エンコード' challenges/*/*/work/recon.md` で即答候補を拾い、検証して提出
3. 残りを `tools/run-all.sh -n 3 -a both`（並列数はレート制限を見て調整）。重い問題は対話の `claude` で `/solve`
4. `tools/status.sh` で回収 → フラグを検証して人間が提出

## 7. 残タスク（本番まで）
0. **最優先**：事務局メールの参加要領PDFを読み、生成AIの利用可否を確認（未確認のまま）
1. 公式ルール原文を `docs/RULES.md` に記録し、AI利用可否・ヒント減点・誤答ペナルティ・フラグ形式を確定
2. Linux 環境で `tools/setup.sh` → `tools/check.sh`
3. 過去問で通し練習1回、設定を微調整
4. GitHub に private リポジトリを作って push（コンテナが消えても残るように）
