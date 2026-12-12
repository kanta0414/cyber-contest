# 運用の詳細（OPS）

AGENTS.md（核。全セッションが読む）から移した運用の詳細。2026-11-29 夜、DESIGN-v5 の Phase 0 で分けた。
- 読むのは、司令塔・単独のセッション・人間。ワーカーは、指示や核の参照で要る節だけを読む。
- 中身は移す前の AGENTS.md と同じ（言葉は変えていない。節の参照だけ書き換えた）。§14・§15 は新しく足した。
- 大会の公式ルールは docs/RULES.md。§2 は U-25 だけの規則（Phase 1 で `contests/<id>/RULES.md` に移す）。

| § | 節 | 移す前の AGENTS.md |
|---|---|---|
| 1 | この作業場所 | 冒頭の1行、「複数セッションの連携」の1行目 |
| 2 | U-25 大会の要点 | 大会ルールの要点（docs/RULES.md より） |
| 3 | OSINT の進め方 | 同じ名前の節 |
| 4 | 解答用ページ（CTFd）の読み取り | 同じ名前の節 |
| 5 | ダウンロードの事前承認 | 同じ名前の節 |
| 6 | 解き方の手順（全文） | 同じ名前の節（核には短くした版） |
| 7 | 複数セッションの連携 | 同じ名前の節 |
| 8 | 利用量と文脈 | 同じ名前の節 |
| 9 | 安全分類器（cyber）が作動したとき | 同じ名前の節 |
| 10 | ツールの場所 | 同じ名前の節（Python の場所は核にも） |
| 11 | 重い処理とメモリ | 同じ名前の節（sandbox の規則は核にも） |
| 12 | 提出の流れ（人間） | 同じ名前の節 |
| 13 | 進め方 | 同じ名前の節 |
| 14 | コネクタを切る（大会用のセッション） | 新規 |
| 15 | 台帳（ledger） | 新規 |

---

## 1. この作業場所
- このリポジトリは防衛省サイバーコンテスト U-25 学生大会（クイズ形式CTF）の作業場所。
- 正式な作業場所はこのリポジトリ（`~/デスクトップ/cyber-contest`）だけ。`~/ctf/modccu25` はツール置き場として使う（§10「ツールの場所」を参照）。

## 2. U-25 大会の要点（docs/RULES.md より）
- 配点は 10/20/30 点の3段階、早解きボーナスなし。全28問（Welcome! 含む）
- **短時間に何度も誤答すると5分間提出不可**。フラグ候補は必ずローカルで再現・形式確認してから人間に渡す。複数候補を総当たりで提出させない
- 誤答そのものに減点はない。そのため人間は、recon が平文で見つけた候補を検証前に1回だけ提出してよい（速攻レーン。`tools/board.sh copy`）。Incorrect なら stuck に戻るので、Claude が引き取って検証する
- **ヒント方針（11/28 人間が決定）: 15:00 までは使わない。15:00 以降、あと一歩まで来ている高配点問題にだけ使う。** ヒントを開くのは人間。AI は「どの問題の何番目のヒントを、何点で」を提案するだけ
- **例外: コスト 0 点のヒントは減点がないので、時刻に関係なくすぐ開く**（README.md の「ヒント: #n: 0点」を見たら board.sh ask で人間に頼む）
- 問題サーバーの接続先は各問題文にある。`tools/import-ctfd.py` が scope.txt の候補を出す
- 本番中（10:00〜18:00）は git commit / push もしない（外部送信と複数セッションの .git 競合を避ける。終了後にまとめて行う）。核の「大会中は commit / push しない」の U-25 での時間帯

## 3. OSINT の進め方
- 画像はまず Claude が自分で見て場所を推定する（看板・内装・言語）。逆画像検索が要るときは人間に依頼する
- 公開情報の検索は WebSearch と内蔵ブラウザで読むだけ。フォーム送信・ログインはしない
- 例題: 羽田 T3（江戸小路）→ チャンギ、投稿時刻から便名を公開フライトDBで特定（FLAG{便名}）
- 公開情報の閲覧（WebSearch、`reference.txt` にある参照サイトの WebFetch、内蔵ブラウザで読むだけ）は scope.txt の例外。参照サイトの WebFetch は hook が許可する（curl など Bash からの通信は scope.txt だけ）。URL や検索語に問題文・配布ファイルの中身を入れない。
- ワーカー（ツールを限定したサブエージェント）には内蔵ブラウザが無い。内蔵ブラウザで読む必要があれば `board.sh ask` で頼む

## 4. 解答用ページ（CTFd）の読み取り（11/28 人間が許可）
- **本番の基本は人間の手順**: 人間が `bash tools/ctfd-console.sh` でスニペットをコピーし、CTFd にログインしたタブのブラウザのコンソールに貼って実行 → `bash tools/ctfd-sync.sh`。tmux の CLI セッションは内蔵ブラウザを持たないため、この方式にする（Claude の利用量も使わない）
- 代わりの方式: Claude デスクトップアプリのセッション（内蔵ブラウザあり）なら、人間がログインした後に Claude が `tools/ctfd-export.js` を実行して取り込んでもよい
- 許可するのは **GET だけ**: `/api/v1/challenges`、`/api/v1/challenges/<id>`、`/api/v1/notifications`、配布ファイル（`/files/...`）
- **禁止**: フラグの送信（`/api/v1/challenges/attempt`）、ヒントの解除（`/api/v1/unlocks`）、アカウント・チーム設定の変更、ほかの参加者の情報の閲覧、短時間の大量アクセス
- ログインとフラグ提出は人間だけが行う。CTFd のホストは scope.txt に書かない
- 手順: `bash tools/ctfd-sync.sh --ids` → その配列を `window.__CTFD_SKIP` に入れて `tools/ctfd-export.js` を実行（先頭に await）→ `bash tools/ctfd-sync.sh`。全ファイルが1つの zip で落ちるので、内蔵ブラウザの保存ダイアログは1回だけ。新しい問題が追加されたら同じ手順で差分だけ取る
- 代わりの方式（Claude が内蔵ブラウザで取り込む）のときだけ: ダウンロードの前に内蔵ブラウザのペインを表示しておく（`mcp__ccd_view__show_pane` で preview）。ペインが隠れていると保存が止まったり保存ダイアログが出たりする（11/28 確認）

## 5. ダウンロードの事前承認（11/28 人間が許可）
- 次のダウンロードは確認なしで行ってよい: CTFd の配布ファイル（§4 の手順）、scope.txt にある問題サーバーからの取得、公式例題・過去問ページの配布ファイル
- 保存先は challenges/<genre>/<name>/files/（または work/）。配布ファイルを直接は実行しない（動かすときは §11「重い処理とメモリ」の sandbox.sh の中だけ）
- それ以外の場所からのダウンロードは、ファイル名・取得元・サイズを示して人間に確認する

## 6. 解き方の手順（全文）
核（AGENTS.md「解き方」）はこの短い版。番号は同じにしてある（手順5 = フラグの形式の確認）。
0. **まず `~/ctf/.venv/bin/python -I tools/recon.py challenges/<genre>/<name>` を実行し、`work/recon.txt` を読む。**
   公式例題8問＋公式過去問4問のうち11問は、これだけでフラグ候補が出た（LLM を使わないので速く、利用上限も減らない）。
1. README.md と files/ を確認し、recon の「!!」行（偽装・隠しファイル・DNS トンネル・削除済みレコード等）から仮説を立てる。
2. ジャンルと定番パターンから仮説を3つまで立て、安いものから試す。
3. 試したことは結果も含めて notes.md に追記する（失敗も書く。交代時の引き継ぎになる）。
4. フラグ候補が出たら、solve.py を最初から実行して再現できることを確認する。
5. 問題文のフラグ形式（本大会の例題は `FLAG{...}`。大文字小文字も含めて問題文を優先）と一致することを確認してから flag.txt に書く。
   - 平文の単語がそのままフラグになる問題（古典暗号など）は大文字小文字に注意。公式過去問「二重の格子」は平文 QUEENVICTORIA に対し正解 `flag{queenvictoria}`（小文字）。
     問題文の解答形式・例に合わせ、判断できなければ flag.txt の2行目以降に別候補を書いて確信度を「中」にする（人間が1つずつ提出する。連打はしない）
   - 「n 行目」などの数え方（0 始まり / 1 始まり）が曖昧なときは、添付画像・期待出力と一致する方を採る（過去問「三角の綻び」は 1 始まり）
   - **ライブの問題サーバー・機器がある問題では、録画・pcap・ログの中に見える値はデモ値・囮とみなす。** ライブで同じ値が返ることを確かめるまで flag.txt に書かない（11/29 の c25 は、録画内の固定値を提出して不正解）
   - **統計判定・ビット推定で復元したフラグは、境界の判定を反転させた候補も2行目以降に書き、確信度は「中」までにする**（11/29 の c11 は、境界の1行の誤判定で1文字違いになり不正解）
6. 最後に「フラグ / 根拠 / 確信度(高中低)」を3行で報告する。

## 7. 複数セッションの連携（自動）
- 共有ボードは `board.tsv`。各ターンの開始時に、hook が `tools/board.sh brief`（作業中・★・☎・件数）の結果を自動で読み込ませる（全体は `board.sh show`）。ほかのセッションの担当状況とフラグはそこで確認する。
- 問題に着手する前に `tools/board.sh claim <genre/name> <自分のセッション名>` を実行する。NG が返ったら、その問題には手を出さず別の問題を選ぶ。
- 10分進展がなければ `tools/board.sh stuck <genre/name> <名前> "<試したことの要約>"` を実行してから止まる。stuck の問題はほかのセッションが claim し直してよい（その前に notes.md を読む）。
- フラグが確定したら `flag.txt` に書き、`tools/board.sh done <genre/name> <名前>` を実行する。フラグの一覧は flag.txt から自動で集計するので、別の一覧ファイルは作らない。
- 状況の共有は board だけで行う（hook が毎ターン表示する）。**done / stuck のたびにほかのセッション全員へ SendMessage で一斉通知しない**（受け取った全セッションが文脈を読み直すので、利用量を大きく消費する）。SendMessage は「この問題を S2 に渡す」など、特定の相手に用があるときだけ使う。
- **1問終えたら（done / stuck / ask）、「フラグ / 根拠 / 確信度」の3行を報告してターンを終える。** 文脈が長いほど1手ごとの消費が増えるため。ただし recon の候補を確かめるだけで数分で終わった軽い問題なら、文脈が 150k 以下のときに限り、続けて次の問題に進んでよい（§8「利用量と文脈」）。
- 人間が `/clear` してから「S<n> 続行」と送ってきたら、docs/PLAN.md §6.2 の S<n> の指示に従い、board と `tools/board.sh todo` を見て自分の担当の未着手から再開する（記憶に頼らず、board と notes.md から状況を読み直す）。
- board の名前は、人間が最初の指示で決めた S1〜S4 を使う（指示がなければ ListAgents に出る自分の名前）。SendMessage の宛先は ListAgents の名前。
- 人間に頼むこと（OSINT の逆画像検索、解釈の確認、ボット対策サイトでの検索など）は `tools/board.sh ask <genre/name> <名前> "<依頼>"` で出す。人間はコックピットで見て対応し、結果を伝えてくる。返事が来たら `claim` し直して続ける。待つ間は別の問題を進める。
- 自分の担当が尽きたら `tools/board.sh todo` の上（配点の高い順）から claim する。モデルと予算は docs/PLAN.md §3.2 に従う。

## 8. 利用量と文脈（11/29 の振り返り。詳細は docs/RETRO.md）
11/29 は5時間枠を78分、リセット後の枠を42分で使い切り、30点問題2問が時間切れになった。消費の8割以上は「長い会話を毎回読み直す・書き直す」費用だった。
- **1問1セッション。** done / stuck / ask を出したらそのセッションは閉じる。次の問題は新しいセッション（デスクトップアプリでも新規作成、CLI なら `/clear`）で `/solve` から始める。
- **文脈が 150k を超えたら乗り換える。** notes.md に「現状・試したこと・次の一手」を書いて、新しいセッションで続ける。長い会話を、休止のあとやモデルの変更のあとに再開しない（会話全体のキャッシュを書き直すことになる）。
- **1問に1本。** 並列にするのは別々の問題だけ。claim が NG なら手を出さない。
- **司令塔は1つ。** サブエージェントや新しいセッションに問題を渡せるのは、人間が決めた1セッションだけ。渡す前に親が `tools/board.sh claim <問題> <サブエージェント名>` を実行し、NG なら渡さない。サブエージェントへの指示にも「最初に claim、NG なら止まる」を書く。
- **進捗・一覧の確認に LLM を使わない。** `tools/board.sh show`（問題名・配点つき）と `tools/board.sh todo` で済ませる。「他のセッションを参照して計画を立てる」セッションは作らない（他の会話を読むのが最も高い）。
- 長い出力は head / grep で絞ってから読む。サブエージェントの並列委任は 30点問題だけ。
- 消費は `tools/ledger.py` で測る（§15）。

## 9. 安全分類器（cyber）が作動したとき
11/29 は 12:38〜12:56 に拒否・停止が続き、c15 を失った。モデル切り替えのたびに長い会話を複製し、全消費の12%を使った。
- 公式メッセージの案内（新しいセッションでやり直す・モデルを変える）に従う。**今の会話を複製して続けない。** docs/PLAN.md §1 で決めたモデルで新しいセッションを作り、notes.md から再開する（文脈は小さく）。
- 同じ問題で2回止まったら、その問題は `board.sh ask` で「分類器で停止」と書いて手放す。言い回しを変えて何度も試さない。人間の手作業に回すか捨てるかは、人間が決める（大会前に PLAN.md §1 で方針を決めておく）。
- 次の大会の前に、Anthropic の Cyber Verification Program（CVP）の申請を人間が済ませておく（PLAN.md §1）。

## 10. ツールの場所
- Python は `~/ctf/.venv/bin/python` だけを使う（11/28 にユーザーが決定）。リポジトリ直下の `.venv` は作らない（`tools/setup.sh` の venv 作成部分は実行しない）。入っているもの: pwntools, pycryptodome, gmpy2, z3, sympy, angr, scapy, owiener, libnum, volatility3, ROPgadget, checksec）
- `~/ctf/modccu25/tools/`: RsaCtfTool、pwndbg、オフライン版 CyberChef（`cyberchef/CyberChef_v10.19.4.html`）
- apt で入れるツール（gdb, ghidra, steghide など）: 未導入なら `~/ctf/modccu25/install_apt.sh` か `tools/setup.sh` を人間が sudo 付きで実行する

## 11. 重い処理とメモリ（PC は 7GB）
- Ghidra は `bash tools/ghidra-decompile.sh <bin>` で使う（全関数の C を work/ に出す。1〜2分。ロックで同時に1本だけ）
- .NET は `ilspycmd -p -o work/ilspy <exe>`、PyInstaller は `pyinstxtractor-ng <exe>` → 中の .pyc を `pycdc`（recon が自動で実行する）
- 配布された .exe / ELF を**直接は実行しない**。動かす必要があるとき（Pwn のローカル試験、gdb、ltrace など）は work/ に写して `bash tools/sandbox.sh -C challenges/<genre>/<name>/work ./<bin>` の中で動かす（bubblewrap。ネットワークなし、書き込めるのは work/ だけ、ホームの認証情報は見えない）。pwntools のローカル試験は `bash tools/sandbox.sh -C <work> ~/ctf/.venv/bin/python -I solve.py`、gdb は `SANDBOX_TTY=1`、.exe は `SANDBOX_WINE=1 ... wine ./x.exe`
- リモートの問題サーバーへの接続（`REMOTE` 付きの solve.py など）は sandbox の外で行う（sandbox の中はネットワークがない）
- ソースが配られた問題は写しを work/ でコンパイルして動かしてよい
- 問題サーバーへの接続は **solve.py に書いて実行する**（接続先を hook が確認できる。`python -c` に直接書いた remote()/connect() も確認するが、変数経由の接続先は見えない）
- 総当たり・hashcat・john はセッション1つだけで回す。始める前に所要時間を見積もって notes.md に書く

## 12. 提出の流れ（人間）
- `tools/board.sh show` の「★ 提出待ち」を、人間が `tools/board.sh copy <genre/name>` でコピーして CTFd で提出し（手打ちしない）、結果を `tools/board.sh submitted <genre/name> ok|ng` で記録する（Claude に「web/a 正解」と言えば Claude が記録してよい）
- ng なら問題は stuck に戻る。担当セッションは notes.md を見直して別候補を探す

## 13. 進め方
- 10分（またはツール呼び出し30回）進展がなければ、notes.md に現状をまとめて止まり、人間に報告する。
- 推測でフラグをでっち上げない。確信が低い場合はそう書く。
- 重い処理（総当たり等）は先に所要時間を見積もってから実行する。

## 14. コネクタを切る（大会用のセッション）
claude.ai のコネクタ（11/29 夜の時点で Claude Docs・Google Drive・Slides・Docs・Sheets・Gmail の6つ、ツール69個）と scheduled-tasks は、何もしなければ大会のセッションにも読み込まれる。問題を解くには要らない。
| 場面 | 切り方 |
|---|---|
| ワーカー（`.claude/agents/*.md` のサブエージェント） | frontmatter の `tools:` で限定済み（Bash, Read, Write, Edit, Grep, Glob。web・osint は WebFetch, WebSearch も）。MCP のツールは入らないので、親のコネクタの設定に関係なく切れている |
| デスクトップアプリの司令塔・単独セッション | セッションを作ったら、まずそのセッションのコネクタを切る。人間がセッションのコネクタ設定で切るか、Claude に「このセッションのコネクタを全部切って」と頼む（Claude は `set_session_connector_enabled` を使い、人間が承認する）。切ったかどうかは `session_connectors_status` で確かめる。内蔵ブラウザ（CTFd の取り込み）と ccd_session_mgmt（get_usage）はアプリのツールなので残る |
| headless（`claude -p`。dispatchd のワーカー） | `--strict-mcp-config` を付け、`--mcp-config` は渡さない（MCP を1つも読み込まない）。ツールは `--tools "Bash,Read,Write,Edit,Grep,Glob"`（web・osint は `,WebFetch,WebSearch` を足す）。`--bare` は hook（scope_guard、ctx_guard）と CLAUDE.md も読まなくなるので、**使わない** |

```bash
claude -p --strict-mcp-config --tools "Bash,Read,Write,Edit,Grep,Glob" --model sonnet --output-format json "<定型の指示>"
```
- 起動時の文脈は `tools/ledger.py --since <開始時刻>` で確かめる（目安 25k 以下。§15）。
- **エージェントの定義（`tools:` など）は、セッションを始めたときに読み込まれる。** 定義を変えたら、司令塔は新しいセッションで始める。古いセッションから出したワーカーは、変える前の定義（全部のツールとコネクタ）のまま動く（11/29 夜に確認）。

## 15. 台帳（ledger）
`tools/ledger.py`。会話の記録（`~/.claude/projects/-home-kanta--------cyber-contest/` の `*.jsonl` と `*/subagents/agent-*.jsonl`）から usage の数字だけを読む。本文・ツールの出力は読まないし、表示もしない。
```bash
~/ctf/.venv/bin/python -I tools/ledger.py --kind sub --since 2026-11-29T10:00
```
```bash
~/ctf/.venv/bin/python -I tools/ledger.py --kind sub --since 2026-11-29T10:00 --summary
```
- 列: start（起動時の文脈）、last（最後の文脈）、calls（呼び出し回数）、ieq（入力換算。入力1、キャッシュ書き込み1.25、キャッシュ読み0.1、出力5）、reread（起動時の文脈を2回目以降に読み直した費用の割合）。
- 1回の呼び出しは、記録の中で内容のブロックごとに複数の行に分かれ、どの行にも同じ usage が付く。ledger は message.id で1回にまとめる。行ごとに数えると、回数と入力換算が約2倍になる。
- 11/29 のサブエージェント13本: start の中央値 53.1k（p25〜p75 は 52.9k〜53.6k）、呼び出し14回、ieq 34万、reread 21%。DESIGN-v5 §0.2 の「26回・61万・24%」は行ごとに数えた値。
- Phase 0 の計測（11/29 夜、sonnet）: 古い定義のままのセッションから出した crypto ワーカーは start 54.3k（ツール43個、うち MCP 31個）。新しいプロセスから出した crypto ワーカーは **start 7.5k**（ツール5個、MCP 0）。headless の親は、既定で 43.4k、`--strict-mcp-config --tools ...` で 13.1k。
