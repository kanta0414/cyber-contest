#!/usr/bin/env bash
# 配布されたバイナリ（ELF、wine 経由の .exe）を隔離して動かす（bubblewrap）。
#   cd challenges/<genre>/<name>/work && bash ../../../../tools/sandbox.sh ./chall
#   bash tools/sandbox.sh -C challenges/pwn/x/work ./chall < input.txt
#   bash tools/sandbox.sh -C challenges/pwn/x/work gdb -q ./chall
#   bash tools/sandbox.sh -C challenges/pwn/x/work ~/ctf/.venv/bin/python -I solve.py   （pwntools の process() でローカル試験）
# 隔離の中身:
#   - ネットワークなし（--unshare-all。VPN の問題サーバーにも届かない。リモートへの攻撃は sandbox の外で行う）
#   - 書き込めるのは作業ディレクトリ（challenges/*/*/work の中だけ）と、使い捨ての /tmp
#   - ホームは空に見える（~/ctf/private、~/.claude の認証情報、ほかの問題は読めない）。venv と pwndbg だけ読み取り専用で見せる
#   - 親が終われば一緒に終わる（--die-with-parent）。端末の乗っ取りを防ぐ（--new-session。gdb など対話が要るときは SANDBOX_TTY=1）
# .exe: SANDBOX_WINE=1 で WINEPREFIX を作業ディレクトリの .wine に置く（初回は数十秒かかる）
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
if [ "${1:-}" = "-C" ]; then cd "$2"; shift 2; fi
[ $# -ge 1 ] || { sed -n '2,13p' "$0"; exit 1; }
command -v bwrap >/dev/null || { echo "NG: bwrap がありません（sudo apt install bubblewrap）" >&2; exit 1; }
wd="$(pwd -P)"
case "$wd/" in
  "$root"/challenges/*/*/work/*) ;;
  *) echo "NG: 作業ディレクトリ challenges/<genre>/<name>/work の中で実行してください（いま: $wd）" >&2; exit 1;;
esac
args=(--ro-bind / / --dev /dev --proc /proc --tmpfs /tmp
      --tmpfs "$HOME" --tmpfs /run/user
      --unshare-all --die-with-parent
      --setenv HOME "$HOME" --setenv TMPDIR /tmp
      --bind "$wd" "$wd" --chdir "$wd")
for ro in "$HOME/ctf/.venv" "$HOME/ctf/modccu25/tools/pwndbg" "$HOME/.gdbinit" "$HOME/.local/share/uv/python" "$HOME/.local/bin" "$root/tools"; do
  [ -e "$ro" ] && args+=(--ro-bind "$ro" "$ro")
done
[ -n "${SANDBOX_TTY:-}" ] || args+=(--new-session)
if [ -n "${SANDBOX_WINE:-}" ]; then mkdir -p "$wd/.wine"; args+=(--setenv WINEPREFIX "$wd/.wine" --setenv WINEDEBUG -all); fi
exec bwrap "${args[@]}" -- "$@"
