# 防衛省サイバーコンテスト U-25 学生大会 — 環境・AI運用設計

> **11/29 以降:** §3〜5（Claude/Codex の運用）は [AGENT-DESIGN.md](AGENT-DESIGN.md)（v4: 司令塔1つ＋バックグラウンドのワーカー＋cockpit）に置き換える。ツール環境（§2）と練習の記録（§6〜7）はこのまま有効。

> 本番: **2026-11-29（日）10:00〜18:00** オンライン・クイズ形式CTF（個人戦・27問・フラグ形式 `FLAG{...}`）
> ⚠️ 生成AI・AIエージェント・自動提出の可否は公式ページに記載なし。**参加要領PDFで確認**し `docs/RULES.md` に追記すること。AIが禁止なら第3〜5章は使わず、第2章（ツール環境）とテンプレだけで戦う。

---

## 0. 勝ち筋

クイズ形式CTFは「難問1つ」より**全問題を素早く広く取る**ゲーム。過去の一般大会ではAIで全自動に近い解き方をした上位層が満点付近に固まった、という報告がある。差がつくのは次の3点。

1. **トリアージ速度** — 開始直後に全問を取り込み、配点・ジャンル・難易度で並べて並列に流す
2. **並列度** — Claude Code のセッションを3〜4本、別問題に同時に当てる（人間は指揮と検証に回る）。Codex は使わない（11/28 決定）
3. **誤答・ヒントの抑制** — フラグは必ずローカル再現で検証してから人間が提出。ヒント減点があるならヒントは最後の手段

## 1. 全体構成

```
┌────────────── 自分のPC ──────────────┐
│  ブラウザ（スコアサーバー：人間のみ操作） │
│                                       │
│  Kali Linux（~/ctf に配置）            │
│   ├─ cyber-contest/  ← このリポジトリ   │
│   ├─ tmux: [claude] [codex] [shell]    │
│   └─ Docker: ctf-toolbox コンテナ       │
└───────────────────────────────────────┘
```

- **ローカル実行が前提**。クラウドのサンドボックスは外部ホストへの通信が制限され、問題サーバーに届かないことがある。
- スコアサーバーのログイン・提出は**人間がブラウザで操作**。問題文と配布ファイルの取り込みだけは、人間がログインした内蔵ブラウザで Claude が GET のみで行う（docs/OPS.md §4「解答用ページ（CTFd）の読み取り」）。
- 問題ファイルは `challenges/<genre>/<name>/files/` に置き、AIはそこだけで作業する。

## 2. ツール環境

### 2.1 ベース
- Kali Linux rolling（amd64）。ワークスペースは日本語を含まないパス（`~/ctf`）に置く
- Kali の python3 は 3.14 のため、`.venv` は uv で 3.12 に固定（pyc 解析用に 3.8/3.10/3.11/3.13 も導入）
- tmux, git, Docker, uv, Node.js（Kali の apt 版）
- Claude Code（導入済みなら setup.sh は触らない）、Codex CLI（`npm i -g @openai/codex`）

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

> **11/28 決定: 当日は Codex を使わない。** Claude Code の並列セッションだけで戦う。Codex 本体と `~/.codex/ctf.config.toml` は残してあるので、方針を変えるなら `codex login` するだけで使える。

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

## 7. Kali での確認（11/28 夕方）
- `~/ctf/.venv`（Python 3.14）を正式な venv とし、check.sh もそれを見るように変更。python libs OK
- sudo 不要なものは導入済み: uv、pycdc/pycdas（`~/ctf/modccu25/tools/pycdc`）、Python 3.8/3.10/3.11/3.12/3.13（uv）、pyjwt・pefile・capstone・pyzipper
- 練習5問を Kali 上で再生成して解き、5/5 一致（pyc 問題は 3.12 で生成・解析）
- 残り MISS（sudo が必要）: gdb, foremost, steghide, stegseek, zsteg, pngcheck, tesseract, zbarimg, ghidra, jadx, docker, codex(node)

## 7.1 公式例題8問での通し練習（11/28 18:22〜）
- 6問（Web・Network・Crypto・Programming・Pwn・Forensics）は約5分で正解と一致
- Misc（画像3枚の LSB にフラグ分割）: 統計だけ見て見落とし → `tools/lsb.py` を追加し、再試行で一致
- OSINT（便名特定）: 画像から羽田 T3 → チャンギまでは Claude が特定。便名は公開フライトDBの検索が必要（WebSearch/ブラウザ）
- 学び: forensics / rev エージェントと AGENTS.md の OSINT 節に追記済み
- CTFd 取り込み（`tools/ctfd-export.js` → `tools/import-ctfd.py`）をローカルの模擬 CTFd で確認。.exe はブラウザに止められるので保存名に `.ctfdl` を付ける

## 7.2 公式過去問4問（mod.go.jp「過去問を紹介！」）
| 問題 | ジャンル | 解法 | 結果 |
|---|---|---|---|
| 三角の綻び | Programming | C の %3→%2・ループ境界・1始まりの行を直して実行 | `flag{32064}` 一致 |
| 怪しい名前解決 | Network | exfil.<base32>.internal-sys.local を連結して base32 | `flag{dn5_tunn3l_3xf1l}` 一致 |
| 二重の格子 | Crypto | ヴィジュネル(CRYPTO) → KEY IS MONARCHY → Playfair | `flag{queenvictoria}` 一致（**小文字**。大文字で出すと誤答だった） |
| 刻まれし証 | Forensics | SQLite の削除済みレコード（freelist）に base64 | `flag{d3l3t3d_s3cr3t_m3ss4g3}` 一致 |

→ recon.py の初手だけで公式例題＋過去問 12問中 11問のフラグ候補が出る（残り OSINT は Web 検索が必要）。

## 7.3 想定トラブルと対策（11/28 見直し）
| 想定 | 影響 | 対策（済み = ✔） |
|---|---|---|
| 開始直後の CTFd 混雑・取り込み失敗 | 全問の着手が遅れる | ✔ zip 1つで取り込み・差分取得（ctfd-sync.sh）。失敗したら数分おいて再実行 |
| ブラウザの複数ダウンロードが止まる | 配布ファイルが揃わない | ✔ zip 1本化。止まったら ctfd-sync.sh が一時ファイルを報告 |
| 連続誤答で5分ロック | 提出が止まる | ✔ 再現済みだけ提出、★提出待ち一覧、submitted ok/ng 記録、別候補は flag.txt 2行目 |
| フラグの大文字小文字・行番号の数え方 | 正解なのに誤答 | ✔ AGENTS.md に判断ルール（過去問の実例つき） |
| solve.py が範囲外ホストに接続 | 規約違反の恐れ | ✔ scope_guard が実行する .py の中の接続先も確認 |
| Claude の利用上限 | 後半に解けなくなる | ✔ recon（LLM 不使用）を先に全問へ。簡単な問題は recon の候補を検証するだけ |
| メモリ不足（7GB で Ghidra＋ブラウザ＋複数セッション） | フリーズ | ✔ Ghidra はロックで1本・1.5GB 上限。当日はほかのアプリを閉じる |
| VPN 切断 | 問題サーバーに届かない | openvpn の ping-restart で自動再接続。`~/ctf/vpn/status.sh` で確認、切れたら connect.sh を再実行 |
| 画面ロック・スリープ | VPN・セッション停止 | 当日朝に電源設定でスリープを無効化（チェックリスト） |
| 同じファイルを複数セッションが編集 | 上書き | ✔ board.sh claim で問題単位に排他。共通ファイルは担当を決めてから |

## 8. 残タスク（本番まで）
1. ~~参加要領PDF~~ / ~~VPN 接続テスト~~ / ~~setup.sh（MISS 0）~~ 完了
2. ~~Codex~~ 当日は使わない（11/28 決定。設定は残置）
3. 当日: VPN → CTFd ログイン（人間）→ Claude が取り込み（ctfd-export.js / import-ctfd.py --add-scope）→ /triage
