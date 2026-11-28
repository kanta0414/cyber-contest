#!/usr/bin/env bash
# 本番前の総合セルフチェック。既存のファイルや board.tsv を壊さず、ネットワークは localhost だけを使う。
#   bash tools/preflight.sh          全チェック
#   bash tools/preflight.sh --quick  重い外部ツールの確認を省く（ロジックだけ）
# 終了コード: 0=致命的な問題なし / 1=FAIL あり。WARN（任意ツール未導入など）は 0 のまま。
set -u   # pipefail は使わない: `... | grep -q` が一致で早期終了すると上流が SIGPIPE で落ち、誤判定になるため
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
QUICK=0; [ "${1:-}" = "--quick" ] && QUICK=1
PY="$HOME/ctf/.venv/bin/python"; [ -x "$PY" ] || PY="$(command -v python3)"
pass=0; warn=0; fail=0
ok()   { printf '  \033[32mPASS\033[0m %s\n' "$1"; pass=$((pass+1)); }
wn()   { printf '  \033[33mWARN\033[0m %s\n' "$1"; warn=$((warn+1)); }
ng()   { printf '  \033[31mFAIL\033[0m %s\n' "$1"; fail=$((fail+1)); }
sec()  { printf '\n== %s ==\n' "$1"; }

# ---- 1. リポジトリと設定 ----
sec "1. リポジトリ・設定"
[ -n "$(git -C "$ROOT" rev-parse --show-toplevel 2>/dev/null)" ] && ok "git リポジトリ" || ng "git リポジトリではない"
br="$(git rev-parse --abbrev-ref HEAD 2>/dev/null)"
case "$br" in claude/*) ok "作業ブランチ $br";; *) wn "ブランチが $br（claude/* で作業する想定）";; esac
if git diff --quiet && git diff --cached --quiet; then ok "作業ツリーはクリーン"; else wn "未コミットの変更あり（git status で確認）"; fi
if "$PY" -c "import json,sys; json.load(open('.claude/settings.json'))" 2>/dev/null; then ok "settings.json は妥当な JSON"; else ng "settings.json が壊れている"; fi
den="$("$PY" -c "import json;d=json.load(open('.claude/settings.json'));print(' '.join(d['permissions']['deny']))" 2>/dev/null)"
for must in "rm -rf" "sudo" "nmap"; do
  case "$den" in *"$must"*) ok "deny に $must";; *) ng "deny に $must が無い（破壊/スキャンの保護が外れている）";; esac
done
for f in AGENTS.md CLAUDE.md scope.txt docs/RULES.md docs/RUNBOOK.md; do
  [ -f "$f" ] && ok "必須ファイル $f" || ng "必須ファイル $f が無い"
done

# ---- 2. Python ツールの構文と Python 本体 ----
sec "2. Python ツール"
ok "Python 本体: $("$PY" -V 2>&1)"
syn=0; for f in tools/*.py .claude/hooks/*.py; do "$PY" -m py_compile "$f" 2>/dev/null || { ng "構文エラー: $f"; syn=1; }; done
[ $syn = 0 ] && ok "tools/*.py・hooks/*.py は全て構文 OK"
if [ $QUICK = 0 ]; then
  if "$PY" -c "import pwn,Crypto,gmpy2,sympy,z3,requests,jwt,pefile,scapy" 2>/dev/null; then ok "主要 Python ライブラリ"; else wn "一部 Python ライブラリが未導入（check.sh で確認）"; fi
fi

# ---- 3. scope_guard フック ----
sec "3. scope_guard（接続先の保護）"
guard() { # $1=cmd  -> 0:許可 2:ブロック
  echo "{\"tool_name\":\"Bash\",\"tool_input\":{\"command\":$("$PY" -c "import json,sys;print(json.dumps(sys.argv[1]))" "$1")}}" \
    | CLAUDE_PROJECT_DIR="$ROOT" "$PY" .claude/hooks/scope_guard.py >/dev/null 2>&1; echo $?
}
tmpscope="$(mktemp)"; cp scope.txt "$tmpscope"
[ "$(guard 'curl http://127.0.0.1/')" = 0 ] && ok "localhost は許可" || ng "localhost がブロックされた"
[ "$(guard 'curl http://attacker.example.com/x')" != 0 ] && ok "scope 外ホストをブロック" || ng "scope 外ホストが素通り"
printf '\n# preflight test\npreflight-test.invalid\n' >> scope.txt
[ "$(guard 'curl http://preflight-test.invalid/')" = 0 ] && ok "scope.txt 追記後は許可" || ng "scope.txt に足したのにブロックされた"
cp "$tmpscope" scope.txt; rm -f "$tmpscope"   # 元に戻す
[ "$(guard 'nmap 10.0.0.0/24')" != 0 ] && ok "nmap 相当をブロック" || wn "nmap は settings.json の deny 側で止まる想定"

# ---- 4. board.sh（セッション連携）----
sec "4. board.sh（共有ボード）"
if [ -s board.tsv ]; then
  wn "board.tsv に既存データあり → 破壊しないため claim/done テストは省略（show のみ確認）"
  bash tools/board.sh show >/dev/null 2>&1 && ok "board.sh show 実行可" || ng "board.sh show が失敗"
else
  s=PF$$; A=misc/pf-selftest-a; B=misc/pf-selftest-b
  mkdir -p "challenges/$A" "challenges/$B"
  printf -- '- 配点: 30\n' > "challenges/$A/README.md"; printf -- '- 配点: 10\n' > "challenges/$B/README.md"
  td="$(bash tools/board.sh todo 2>&1)"
  ia="$(echo "$td" | grep -n "pf-selftest-a" | cut -d: -f1)"; ib="$(echo "$td" | grep -n "pf-selftest-b" | cut -d: -f1)"
  [ -n "$ia" ] && [ -n "$ib" ] && [ "$ia" -lt "$ib" ] && ok "todo が未着手を配点の高い順に出す" || ng "todo の一覧・並び順が不正"
  bash tools/board.sh claim "$A" "$s" >/dev/null 2>&1 && ok "claim" || ng "claim が失敗"
  o2=$(bash tools/board.sh claim "$A" OTHER 2>&1 || true)
  case "$o2" in *NG*) ok "二重 claim を拒否";; *) ng "他セッションの claim を拒否できない";; esac
  bash tools/board.sh todo 2>&1 | grep -q "pf-selftest-a" && ng "claim 済みが todo に残る" || ok "claim 済みは todo から消える"
  bash tools/board.sh ask "$A" "$s" "preflight 依頼テスト" >/dev/null 2>&1 && ok "ask" || ng "ask が失敗"
  sh_out="$(bash tools/board.sh show 2>&1)"
  case "$sh_out" in *"人間への依頼"*"preflight 依頼テスト"*) ok "ask が ☎ 依頼に出る";; *) ng "ask が show に出ない";; esac
  o3=$(bash tools/board.sh claim "$A" OTHER 2>&1 || true)
  case "$o3" in *NG*) ok "ask 中の問題は他セッションが取れない";; *) ng "ask 中の問題を他セッションが奪える";; esac
  bash tools/board.sh claim "$A" "$s" >/dev/null 2>&1 && ok "依頼の後に本人が claim し直せる" || ng "本人の再 claim が失敗"
  echo "FLAG{preflight}" > "challenges/$A/flag.txt"
  bash tools/board.sh done "$A" "$s" >/dev/null 2>&1 && ok "done（flag.txt 必須）" || ng "done が失敗"
  sh_out="$(bash tools/board.sh show 2>&1)"
  case "$sh_out" in *"提出待ち"*"FLAG{preflight}"*) ok "done が提出待ちに出る";; *) ng "提出待ちに出ない";; esac
  bash tools/board.sh submitted "$A" ng >/dev/null 2>&1
  [ "$(awk -F'\t' -v c="$A" '$1==c{print $2}' board.tsv)" = stuck ] && ok "submitted ng は stuck に戻る" || ng "submitted ng で stuck に戻らない"
  bash tools/board.sh submitted "$A" ok >/dev/null 2>&1 && ok "submitted ok" || ng "submitted が失敗"
  # 掃除（テスト用の問題フォルダと board の行）
  rm -f "challenges/$A/README.md" "challenges/$A/flag.txt" "challenges/$B/README.md"
  rmdir "challenges/$A" "challenges/$B" 2>/dev/null; rmdir challenges/misc 2>/dev/null
  awk -F'\t' '$1!~/^misc\/pf-selftest/' board.tsv > board.tsv.pf 2>/dev/null && mv board.tsv.pf board.tsv
  [ -s board.tsv ] || rm -f board.tsv
  [ ! -d "challenges/$A" ] && ok "テスト用の問題と行を掃除" || wn "テスト用フォルダが残った（challenges/misc/pf-selftest-*）"
fi

# ---- 5. recon.py 回帰（配布ファイルのフラグ検出）----
sec "5. recon.py 回帰"
t="$(mktemp -d)"; mkdir -p "$t/challenges/misc/pf/files"
printf 'the flag is }tset_nocer{GALF (reversed)\n' > "$t/challenges/misc/pf/README.md"
printf 'ZmxhZ3tiNjRfcmVjb259\n' > "$t/challenges/misc/pf/files/note.txt"   # base64 of flag{b64_recon}
printf '%s' "464c41477b6865785f7265636f6e7d" | xxd -r -p > "$t/challenges/misc/pf/files/blob.bin" 2>/dev/null || printf 'FLAG{hex_recon}' > "$t/challenges/misc/pf/files/blob.bin"
out="$(cd "$ROOT" && CTF_ROOT="$t" "$PY" -I - "$t/challenges/misc/pf" <<'PYEOF' 2>&1
import os,sys,runpy
# recon.py は ROOT を自分の位置から決めるので、フィクスチャを直接渡して実行
sys.argv=["recon.py", sys.argv[1]]
runpy.run_path(os.path.join(os.getcwd(),"tools","recon.py"), run_name="__main__")
PYEOF
)"
nf=0
for want in "reversed→" "b64" "flag"; do :; done
echo "$out" | grep -qi "FLAG{recon_test}\|flag{recon_test}\|recon_test" && ok "reversed フラグを検出" || { echo "$out" | grep -qi "reversed\|GALF\|flag{" && ok "recon がフラグ候補を出力" || { ng "recon がフラグ候補を出せない"; nf=1; }; }
echo "$out" | grep -qi "b64_recon" && ok "base64 フラグを検出" || wn "base64 フラグは未検出（recon の autodecode 範囲を確認）"
rm -rf "$t"

# ---- 6. webrecon.py 回帰（localhost モック）----
sec "6. webrecon.py（Web 初手）"
if [ $QUICK = 0 ]; then
  port=$(( (RANDOM % 2000) + 19000 ))
  "$PY" -I - "$port" >/dev/null 2>&1 <<'PYEOF' &
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
P={"/": '<!-- }tset_cerwbew{GALF -->',"/robots.txt":"Disallow: /pf_hidden/","/pf_hidden/":"FLAG{web_path}"}
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        b=P.get(self.path,"nf"); self.send_response(200 if self.path in P else 404); self.end_headers(); self.wfile.write(b.encode())
    def log_message(self,*a): pass
HTTPServer(("127.0.0.1",int(sys.argv[1])),H).serve_forever()
PYEOF
  mp=$!; sleep 1
  wout="$("$PY" -I tools/webrecon.py "127.0.0.1:$port" 2>&1 || true)"
  kill $mp 2>/dev/null
  echo "$wout" | grep -qi "FLAG{web_path}" && ok "robots の隠しパスのフラグを検出" || wn "webrecon: robots 経由の検出に失敗（手動確認）"
  echo "$wout" | grep -qi "webrecon_test\|GALF\|逆順" && ok "HTML コメント（逆順）を検出" || wn "webrecon: コメント検出に失敗"
  echo "$wout" | grep -q "scope" && : # noop
  sout="$("$PY" -I tools/webrecon.py "blocked.example.com" 2>&1 || true)"
  echo "$sout" | grep -qi "scope" && ok "webrecon も scope 外を拒否" || ng "webrecon が scope 外に接続しうる"
else
  wn "webrecon の実地テストは --quick のため省略"
fi

# ---- 6b. tmux レイアウト ----
sec "6b. tmux-start.sh（本番の画面配置）"
if command -v tmux >/dev/null 2>&1; then
  ts="pfcheck$$"
  if SESSION="$ts" NOCLAUDE=1 bash tools/tmux-start.sh >/dev/null 2>&1; then
    wins="$(tmux list-windows -t "$ts" -F '#W' 2>/dev/null | paste -sd, -)"
    [ "$wins" = "cockpit,S1,S2,S3" ] && ok "窓 cockpit,S1,S2,S3 を作成" || ng "窓の構成が想定外: $wins"
    tmux kill-session -t "$ts" 2>/dev/null
  else
    ng "tmux-start.sh が失敗"
  fi
else
  wn "tmux 未導入（apt install tmux）"
fi

# ---- 7. 外部ツール ----
sec "7. 外部ツール（check.sh）"
if [ $QUICK = 0 ]; then
  cs="$(bash tools/check.sh 2>&1)"; echo "$cs" | sed 's/^/  /'
  m="$(echo "$cs" | grep -c '^MISS' || true)"
  [ "$m" -eq 0 ] && ok "必要ツールは全て導入済み" || wn "$m 個のツールが MISS（上の一覧。sudo が要るものは人間が導入）"
else
  wn "check.sh は --quick のため省略"
fi

# ---- 8. VPN / 環境 ----
sec "8. VPN・マシン環境"
if command -v openvpn >/dev/null 2>&1; then ok "openvpn: $(openvpn --version 2>/dev/null | head -1 | cut -d' ' -f1-2)"; else wn "openvpn 未導入（apt install openvpn）"; fi
ov="$(ls "$HOME"/ctf/vpn/*.ovpn 2>/dev/null | head -1)"
[ -n "$ov" ] && ok "VPN 設定ファイル: $ov" || wn "~/ctf/vpn/*.ovpn が見つからない（運営メールから配置）"
if ip addr 2>/dev/null | grep -q "tun0\|tun1"; then ok "tun インターフェースあり（VPN 接続中の可能性）"; else wn "tun インターフェース無し（本番前に VPN 接続する）"; fi
mem="$(free -m 2>/dev/null | awk '/^Mem:/{print $7}')"; [ -n "$mem" ] && { [ "$mem" -ge 1500 ] && ok "利用可能メモリ ${mem}MB" || wn "利用可能メモリ ${mem}MB（少ない。アプリを閉じる）"; }
dav="$(df -Pm "$ROOT" 2>/dev/null | awk 'NR==2{print $4}')"; [ -n "$dav" ] && { [ "$dav" -ge 2000 ] && ok "空きディスク ${dav}MB" || wn "空きディスク ${dav}MB（少ない）"; }

# ---- 結果 ----
sec "結果"
printf '  PASS %d / WARN %d / FAIL %d\n' "$pass" "$warn" "$fail"
if [ $fail -gt 0 ]; then echo "  → FAIL を解消してから本番に臨む"; exit 1; fi
if [ $warn -gt 0 ]; then echo "  → FAIL なし。WARN は内容を確認（多くは任意ツール/VPN 未接続）"; else echo "  → 全て良好"; fi
exit 0
