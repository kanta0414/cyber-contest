#!/usr/bin/env bash
# Ghidra headless で全関数を逆コンパイルし、C 風ソースを1ファイルにまとめる（配布ファイルは実行しない）
# usage: bash tools/ghidra-decompile.sh <バイナリ> [出力 .c]    既定の出力: <問題>/work/<名前>.decomp.c
# メモリが少ない（7GB）ので同時に1本だけ。GHIDRA_MAXMEM で上限を変えられる（既定 1536M）
set -euo pipefail
bin="$(realpath "$1")"
root="$(cd "$(dirname "$0")/.." && pwd)"
chal="$(dirname "$(dirname "$bin")")"
out="${2:-$([ -d "$chal/work" ] && echo "$chal/work" || dirname "$bin")/$(basename "$bin").decomp.c}"
proj="$(mktemp -d "${TMPDIR:-/tmp}/ghidra-XXXXXX")"
exec 9>"${XDG_RUNTIME_DIR:-/tmp}/ghidra-ctf.lock"; flock 9   # 同時実行を防ぐ（メモリ節約）
export GHIDRA_MAXMEM="${GHIDRA_MAXMEM:-1536M}"
/usr/share/ghidra/support/analyzeHeadless "$proj" p -import "$bin" -overwrite \
  -scriptPath "$root/tools/ghidra" -postScript ExportDecomp.java "$out" \
  -deleteProject -max-cpu 2 > "$proj.log" 2>&1 || { tail -20 "$proj.log"; exit 1; }
grep -h 'ExportDecomp:' "$proj.log" || true
rm -rf -- "$proj" "$proj.log"
echo "$out"
