#!/usr/bin/env bash
# usage: tools/new-chal.sh <genre> <name>
set -euo pipefail
[ $# -eq 2 ] || { echo "usage: $0 <genre> <name>"; exit 1; }
d="challenges/$1/$2"
mkdir -p "$d/files" "$d/work"
[ -f "$d/README.md" ] || printf '# %s (%s)\n\n配点: \nフラグ形式: \n\n## 問題文\n\n' "$2" "$1" > "$d/README.md"
touch "$d/notes.md"
echo "$d"
