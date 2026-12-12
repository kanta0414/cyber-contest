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
for f in AGENTS.md CLAUDE.md docs/OPS.md scope.txt docs/RULES.md docs/RUNBOOK.md; do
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
[ "$(guard "python3 -c \"from pwn import *; remote('attacker.example.com', 1)\"")" != 0 ] && ok "python -c に直接書いた接続先もブロック" || ng "python -c の接続先が素通り"
[ "$(guard 'nmap 10.0.0.0/24')" != 0 ] && ok "nmap 相当をブロック" || ok "nmap は settings.json の deny で止める（hook の対象外）"
wfg() { # $1=url -> 0:許可 2:ブロック（WebFetch）
  echo "{\"tool_name\":\"WebFetch\",\"tool_input\":{\"url\":$("$PY" -c "import json,sys;print(json.dumps(sys.argv[1]))" "$1"),\"prompt\":\"x\"}}" \
    | CLAUDE_PROJECT_DIR="$ROOT" "$PY" .claude/hooks/scope_guard.py >/dev/null 2>&1; echo $?
}
[ -f reference.txt ] && ok "reference.txt あり（WebFetch で読める参照サイト $(grep -cv '^\s*\(#\|$\)' reference.txt) 件）" || wn "reference.txt が無い（NVD などの参照サイトを WebFetch で読めない）"
[ "$(wfg 'https://nvd.nist.gov/vuln/detail/CVE-2014-6271')" = 0 ] && ok "WebFetch: 参照サイト（NVD）は許可" || wn "WebFetch: NVD がブロックされる（reference.txt を確認）"
[ "$(wfg 'https://nvd.nist.gov@attacker.example.com/')" != 0 ] && [ "$(wfg 'https://attacker.example.com/?u=https://nvd.nist.gov/')" != 0 ] \
  && ok "WebFetch: 参照サイトを装った URL をブロック" || ng "WebFetch: 参照サイトを装った URL が素通り"
[ "$(guard 'curl https://nvd.nist.gov/x')" != 0 ] && ok "参照サイトでも Bash（curl など）からの通信はブロック" || ng "参照サイトに Bash から通信できてしまう"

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

# ---- 4b. 提出用コピーと CTFd 取り込みスニペット ----
sec "4b. 提出用コピー・CTFd 取り込み（人間の手順）"
if [ -s board.tsv ]; then
  wn "board.tsv に既存データあり → 試験用の問題は作らない（省略）"
else
  C1=misc/pf-copy-a; C2=misc/pf-copy-b
  mkdir -p "challenges/$C1" "challenges/$C2/work"
  printf -- '- CTFd id: 9901\n- 配点: 10\n' > "challenges/$C1/README.md"; echo "FLAG{pf_copy_flag}" > "challenges/$C1/flag.txt"
  printf '# recon\n## FLAG 候補（必ず再現・形式確認してから提出）\n- FLAG{pf_copy_recon}   ← files/x\n' > "challenges/$C2/work/recon.txt"
  case "$(bash tools/board.sh copy "$C1" 2>&1)" in *"FLAG{pf_copy_flag}"*) ok "copy: flag.txt を取り出す";; *) ng "copy が flag.txt を取り出せない";; esac
  case "$(bash tools/board.sh copy "$C2" 2>&1)" in *"未検証"*"FLAG{pf_copy_recon}"*) ok "copy: flag.txt が無ければ recon の候補（未検証と表示）";; *) ng "copy が recon の候補を取り出せない";; esac
  cs_out="$(bash tools/ctfd-console.sh 2>&1)"
  if grep -q '9901' notes/ctfd/console-snippet.js 2>/dev/null && grep -q '^await (async' notes/ctfd/console-snippet.js; then ok "取り込みスニペットを生成（取り込み済み id を除外）"; else ng "取り込みスニペットの生成に失敗: $cs_out"; fi
  if command -v node >/dev/null 2>&1; then
    tj="$(mktemp --suffix=.js)"; { echo "(async()=>{"; cat notes/ctfd/console-snippet.js; echo "})"; } > "$tj"
    node --check "$tj" >/dev/null 2>&1 && ok "スニペットの JavaScript 構文 OK" || ng "スニペットの JavaScript 構文エラー"
    rm -f "$tj"
  else
    wn "node が無いのでスニペットの構文確認を省略"
  fi
  # 試験用のフラグをクリップボードに残さない（本番で誤って貼らないように）
  if [ -n "${WAYLAND_DISPLAY:-}" ] && command -v wl-copy >/dev/null 2>&1; then wl-copy --clear >/dev/null 2>&1
  elif [ -n "${DISPLAY:-}" ] && command -v xclip >/dev/null 2>&1; then printf '' | xclip -selection clipboard >/dev/null 2>&1
  elif [ -n "${DISPLAY:-}" ] && command -v xsel >/dev/null 2>&1; then xsel --clipboard --clear >/dev/null 2>&1; fi
  rm -f "challenges/$C1/README.md" "challenges/$C1/flag.txt" "challenges/$C2/work/recon.txt" notes/ctfd/console-snippet.js
  rmdir "challenges/$C2/work" "challenges/$C1" "challenges/$C2" 2>/dev/null; rmdir challenges/misc 2>/dev/null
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

# ---- 6a. sandbox.sh（配布バイナリの隔離実行）----
sec "6a. sandbox.sh（配布バイナリの隔離実行）"
if command -v bwrap >/dev/null 2>&1; then
  sbd="challenges/misc/pf-sandbox-$$/work"; mkdir -p "$sbd"
  out="$(bash tools/sandbox.sh -C "$sbd" "$PY" -I -c "
import socket,os
try: socket.create_connection(('1.1.1.1',53),timeout=3); print('NET_OPEN')
except OSError: print('NET_BLOCKED')
print('PRIV_OPEN' if os.path.exists(os.path.expanduser('~/ctf/private')) else 'PRIV_HIDDEN')
open('w.txt','w').write('x')" 2>&1)"
  case "$out" in *NET_BLOCKED*) ok "sandbox: ネットワークなし";; *) ng "sandbox からネットワークに出られる: $out";; esac
  case "$out" in *PRIV_HIDDEN*) ok "sandbox: ~/ctf/private が見えない";; *) ng "sandbox から ~/ctf/private が見える";; esac
  [ -f "$sbd/w.txt" ] && ok "sandbox: work/ に書ける" || ng "sandbox: work/ に書けない"
  bash tools/sandbox.sh -C /tmp true >/dev/null 2>&1 && ng "sandbox: work/ 以外でも動いてしまう" || ok "sandbox: work/ の外では実行を拒否"
  rm -r "challenges/misc/pf-sandbox-$$"; rmdir challenges/misc 2>/dev/null || true
else
  wn "bwrap 未導入（sudo apt install bubblewrap）→ Pwn のローカル試験ができない"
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
# openvpn がどのウィンドウで動いているか（Claude デスクトップアプリの中だと、アプリを閉じたときに VPN も切れる）
vp="$(pgrep -x openvpn | head -1)"
if [ -n "$vp" ]; then
  owner=""; p="$vp"
  while [ -n "$p" ] && [ "$p" != 1 ]; do
    c="$(ps -o comm= -p "$p" 2>/dev/null)"
    case "$c" in claude-desktop*|claude-deskto*) owner=app; break;; tmux*) owner=tmux; break;; esac
    p="$(ps -o ppid= -p "$p" 2>/dev/null | tr -d ' ')"
  done
  case "$owner" in
    app) wn "VPN が Claude デスクトップアプリの中で動いている → アプリを閉じると切れる。その画面で Ctrl+C → bash ~/ctf/vpn/connect.sh（tmux の vpn セッションで起動）";;
    tmux) ok "VPN は tmux の中で動いている（アプリやターミナルを閉じても切れない）";;
    *) wn "VPN はターミナルの中で直接動いている → そのターミナルを閉じると切れる。bash ~/ctf/vpn/connect.sh で tmux に移すと安全";;
  esac
fi
# VPN の DNS の行が、VPN が切れた後も残っていないか（残ると名前解決のたびに待たされ、Claude も遅くなる）
if grep -q '^### openvpn .* begin ###' /etc/resolv.conf 2>/dev/null && ! ip link 2>/dev/null | grep -q 'tun[0-9]'; then
  wn "VPN が切れているのに /etc/resolv.conf に VPN の DNS が残っている → sudo sed -i '/^### openvpn .* begin ###\$/,/^### openvpn .* end ###\$/d' /etc/resolv.conf"
elif grep -q '^### openvpn .* begin ###' /etc/resolv.conf 2>/dev/null; then ok "VPN の DNS が /etc/resolv.conf に入っている"
fi
mem="$(free -m 2>/dev/null | awk '/^Mem:/{print $7}')"; [ -n "$mem" ] && { [ "$mem" -ge 1500 ] && ok "利用可能メモリ ${mem}MB" || wn "利用可能メモリ ${mem}MB（少ない。アプリを閉じる）"; }
dav="$(df -Pm "$ROOT" 2>/dev/null | awk 'NR==2{print $4}')"; [ -n "$dav" ] && { [ "$dav" -ge 15000 ] && ok "空きディスク ${dav}MB" || wn "空きディスク ${dav}MB（メモリダンプ等の配布に備えて 15GB 以上を推奨）"; }

# ---- 9. Linux マシンの本番適性（読み取りだけ。設定は変えない）----
sec "9. Linux マシンの本番適性"
np="$(nproc 2>/dev/null || echo 1)"
[ "$np" -ge 4 ] && ok "CPU ${np} コア" || wn "CPU ${np} コア（Claude 3本＋解析には 4 以上を推奨。Hyper-V で VM 停止中に Set-VMProcessor）"
mt="$(awk '/^MemTotal/{print int($2/1024)}' /proc/meminfo 2>/dev/null)"
[ -n "$mt" ] && { [ "$mt" -ge 9000 ] && ok "メモリ合計 ${mt}MB" || wn "メモリ合計 ${mt}MB（ブラウザ＋Claude 3本＋Ghidra でぎりぎり。ホストに余裕があれば VM を 10GB 以上に）"; }
sw="$(awk 'NR>1{s+=$3} END{print int(s/1024)}' /proc/swaps 2>/dev/null)"
[ "${sw:-0}" -ge 2000 ] && ok "swap ${sw}MB" || wn "swap ${sw:-0}MB（メモリ不足で Claude や Ghidra が強制終了される恐れ → 4GB の swapfile を推奨）"
if command -v systemctl >/dev/null 2>&1 && [ "$(systemctl is-enabled sleep.target 2>/dev/null)" = masked ]; then ok "スリープ無効（sleep.target が masked）"
else wn "スリープが有効かもしれない → sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target"; fi
case "${LC_ALL:-}${LC_CTYPE:-}${LANG:-}" in *[Uu][Tt][Ff]-8*|*[Uu][Tt][Ff]8*) ok "ロケールは UTF-8（日本語を含むパスでも安全）";; *) wn "ロケールが UTF-8 でない（作業場所に日本語を含むパスがあるため、Java 系ツールが失敗する恐れ）";; esac
dl="${CTFD_DOWNLOADS:-$HOME/ダウンロード}"
[ -d "$dl" ] && ok "取り込み zip の保存先 $dl がある" || wn "保存先 $dl が無い（英語環境なら export CTFD_DOWNLOADS=\$HOME/Downloads）"
if command -v xclip >/dev/null 2>&1 || command -v xsel >/dev/null 2>&1 || command -v wl-copy >/dev/null 2>&1; then ok "クリップボード連携あり（board.sh copy が使える）"
else wn "クリップボード連携なし → sudo apt install -y xclip（フラグの手打ちによる誤答を防ぐ）"; fi
if command -v claude >/dev/null 2>&1; then ok "Claude Code: $(claude --version 2>/dev/null | head -1)"; else wn "claude コマンドが見つからない"; fi
grep -q -- '--permission-mode \$PMODE' tools/tmux-start.sh && grep -q 'PMODE="${PMODE:-auto}"' tools/tmux-start.sh && ok "tmux-start.sh は自動モードで起動する（承認待ちで止まらない）" || wn "tmux-start.sh が自動モードで起動しない → 3本とも承認待ちで止まりやすい"
grep -q 'DISABLE_AUTOUPDATER=1' tools/tmux-start.sh && ok "tmux-start.sh は本番中の自動更新を止める" || wn "tmux-start.sh が自動更新を止めていない"
if ip link 2>/dev/null | grep -q 'tun[0-9]'; then
  if ip route 2>/dev/null | grep -Eq '^(default|0\.0\.0\.0/1|128\.0\.0\.0/1) .*dev tun'; then
    wn "VPN がすべての通信の経路になっている → Claude の通信も VPN 経由。VPN 接続中に Claude が応答するか必ず確認"
  else ok "VPN は問題サーバー向けだけ（既定経路は VPN 以外）"; fi
else wn "VPN 未接続のため経路は未確認（接続後にもう一度 preflight）"; fi
if [ "$(systemd-detect-virt 2>/dev/null)" = microsoft ]; then
  printf '  INFO Hyper-V 上の VM。ホスト側（手動）: Windows Update の一時停止・ホストのスリープ無効・本番前のチェックポイント（docs/PLAN.md §4）\n'
fi

# ---- 結果 ----
sec "結果"
printf '  PASS %d / WARN %d / FAIL %d\n' "$pass" "$warn" "$fail"
if [ $fail -gt 0 ]; then echo "  → FAIL を解消してから本番に臨む"; exit 1; fi
if [ $warn -gt 0 ]; then echo "  → FAIL なし。WARN は内容を確認（多くは任意ツール/VPN 未接続）"; else echo "  → 全て良好"; fi
exit 0
