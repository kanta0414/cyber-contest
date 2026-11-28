#!/usr/bin/env bash
# usage: tools/run-all.sh [-n 並列数] [-a claude|codex|both] [問題ディレクトリ ...]
# 未解決の問題すべてに recon をかけ、AI を非対話で並列に走らせる。ログは work/agent-<ai>.log。
# 人間は tools/status.sh で状況を見て、flag.txt の中身を検証してから自分で提出する。
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
N=3; AI=claude
while getopts "n:a:" o; do case "$o" in n) N="$OPTARG";; a) AI="$OPTARG";; *) exit 1;; esac; done
shift $((OPTIND-1))
if [ $# -gt 0 ]; then targets=("$@"); else
  targets=(); for d in challenges/*/*/; do d="${d%/}"; [ -f "$d/README.md" ] && [ ! -s "$d/flag.txt" ] && targets+=("$d"); done
fi
[ ${#targets[@]} -gt 0 ] || { echo "未解決の問題がありません"; exit 0; }

run_one() {
  local d="$1" ai="$2"
  tools/recon.sh "$d" >/dev/null
  case "$ai" in
    claude) claude -p "/solve $d" > "$d/work/agent-claude.log" 2>&1 ;;
    codex)  codex exec -p ctf "$d の README.md と work/recon.md を読み、AGENTS.md の手順で解け。flag.txt と notes.md を残せ。" > "$d/work/agent-codex.log" 2>&1 ;;
  esac
  if [ -s "$d/flag.txt" ]; then echo "[解決] $d ($ai): $(head -1 "$d/flag.txt")"; else echo "[未解決] $d ($ai)"; fi
}
export -f run_one

i=0
for d in "${targets[@]}"; do
  ai="$AI"; [ "$AI" = both ] && { [ $((i % 2)) -eq 0 ] && ai=claude || ai=codex; }
  printf '%s\t%s\n' "$d" "$ai"; i=$((i+1))
done | xargs -P "$N" -L 1 bash -c 'run_one "$0" "$1"'
echo "---"; tools/status.sh
