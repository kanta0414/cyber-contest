#!/usr/bin/env bash
# usage: tools/status.sh — 全問題の状態を一覧（解決済み / 進行中 / 未着手）。提出状況の確認用。
cd "$(dirname "$0")/.." || exit 1
printf '%-34s %-6s %-8s %s\n' 問題 配点 状態 フラグ
for d in challenges/*/*/; do
  d="${d%/}"; [ -f "$d/README.md" ] || continue
  pts="$(grep -m1 -oE '配点: *[0-9]+' "$d/README.md" | grep -oE '[0-9]+')"
  if [ -s "$d/flag.txt" ]; then st=解決; fl="$(head -1 "$d/flag.txt")"
  elif [ -s "$d/notes.md" ]; then st=進行中; fl="$(tail -1 "$d/notes.md" | cut -c1-40)"
  else st=未着手; fl=""; fi
  printf '%-34s %-6s %-8s %s\n' "${d#challenges/}" "${pts:--}" "$st" "$fl"
done
