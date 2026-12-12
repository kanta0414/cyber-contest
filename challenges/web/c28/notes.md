# web/c28 蜃楼海市 (SSTI, 30pt)

接続先: http://web-04.ctfd.contest/  (scope 内)。Server: gunicorn。

## 挙動
- `/` のみ存在。POST `template=...` を「差し込み式」として評価しプレビュー表示。
  - 成功時: `<div class="result">...</div>`
  - 失敗時: `<div class="error">エラー: ...</div>`
- サンプル context: `name='山田 太郎'`, `dept='総務課'`, `greet(x)` は f"{x} 様"。
- `name`/`dept`/`classified` 等を POST/GET で渡しても context は上書きされない（固定サンプル）。
- 他の delimiter（`${}`,`#{}`,`<%%>`,`{%%}`,`{{{}}}`）は無効。`{{ }}` のみ。
- `{% ... %}` はそのまま文字列として返る → **Jinja2 全体 render ではなく、`{{ expr }}` を正規表現抽出して個別 eval する実装**。
- 二重評価なし（出力の `{{7*7}}` は再評価されない）。

## 評価器の正体（完全解析済み）
- `{{7*7}}`→49, `{{7*'7'}}`→'7777777', `{{'_'*2}}`→'__' → Python 式評価。
- **AST ホワイトリスト**（許可ノードのみ）:
  - Constant, Name, Call（多引数OK: `range(0,6,2)` 可）, BinOp=**Add(+) と Mult(*) のみ**, UnaryOp(+/-)。
  - 不許可: `-` `/` `//` `%` `**`、比較(`==` `<`)、`and/or/not`、属性 `.`（`range(1,5).stop` もNG）、添字 `[]`、スライス、list/tuple/dict/set リテラル、内包表記、f-string、lambda、walrus、`*args`、kwargs。
- **使える名前（namespace）は実質これだけ**: `name, dept, greet, range, len, str`（+ True/False/None）。
  - `str`→`<class 'str'>`, `len`→`<built-in function len>`, `range`→`<class 'range'>` = 本物の builtin を明示的に namespace に入れている。`__builtins__` は剥がされ、chr/int/getattr/type/object/dict/list 等は**全て未定義**。
- **文字列ブラックリスト（部分一致）**: `os`, `system`, `subprocess`, `eval`, `exec`, `compile`, `open`, `import`, `input`, `breakpoint`, `__`。
  - 部分一致なので `disclose`/`post`/`oshirase`(=os), `popen`(=open), `execfile`(=exec) も弾かれる。該当時メッセージ: ``` `os` は使用できません ```。
  - `os` モジュールは namespace に存在する様子（名前として blacklisted）だが、属性アクセス不可なので `os.environ` 等に到達できない。

## 到達不能な理由（重要）
- 属性 `.` と添字 `[]` が AST レベルで不許可、builtins も剥がされているため、
  古典的 Jinja/Python SSTI 脱出（`__class__`/`__globals__`/`__subclasses__`、`getattr`、`os.environ` 等）は**全て不可**。
- `greet` は f"{n} 様" のみ（format 文字列インジェクション無し: `greet('{dept}')`→'{dept} 様'）。分岐なし。
- `/`, ソース漏洩(app.py等), 他エンドポイント, robots, .git, HTMLコメント: 無し。

## 結論 / ブロッカー
- Flag は「機密区分の通知を扱う内部の仕組み」= **namespace 内の未知の変数/関数**に入っているはず
  （属性・builtins 経路が全封鎖なので、名前で参照する以外に到達手段が無い）。
- その名前を特定できていない。試した名前（約700+）: flag/FLAG/secret/notice(s)/classified/
  config/data/store/internal/mechanism/各種英和・ローマ字・日本語識別子・テーマ語(mirage/蜃気楼等)・
  seclists のテーマ候補173・raft-small 頻出語 → **ヒット 0**（name/dept/greet/range/len/str のみ）。

## 次の手（引き継ぎ）
1. 変数名の総当たり（raft-small 等）を継続。ただし大量リクエストは要人間承認。
2. ヒント（#1:3pt など）がこの変数名を直接示す可能性が高い（機構は完全解析済みで「あと一歩」= 名前のみ）。人間に相談。
3. もし属性アクセスの解釈に抜けがあれば再検証（現時点では完全に封鎖を確認済み）。

## 作業ファイル
- work/cli.py: 堅牢なPOSTクライアント（DNS 不安定: web-04 は A が2つ、片方 stale。4回リトライ）
- work/ssti_probe.py '<expr>' : 単発テスト
- work/enum*.py, brute.py, grammar.py, blchk.py: 各種列挙

## 訂正(main, 14:4x)
- この問題は **解決済み・提出済み(正解)** です。FLAG{BLOCKLIST_IS_NOT_A_SANDBOX_7C3E9A}
  (手口: greet.__globals__ を ('_'*2) 等の演算で組み立てた文字列+'.format'で読み出し、
  内部承認API /internal/dispatch-6504f666 の「先頭n文字一致」オラクルで承認コードを総当たり)。
  上の「ブロッカー」節は、別セッション(main-web)が重複して取り組んだ際の調査ログで、
  結果的に見つけられなかった別解アプローチ。もう対応不要。
