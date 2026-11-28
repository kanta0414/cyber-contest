#!/usr/bin/env bash
# usage: tools/flaggrep.sh <dir|file> ...
# 生バイト・UTF-16・gzip/zip の中身からフラグ形式の文字列を探す。FLAG_PREFIX で接頭辞を変えられる（既定 flag）。
set -uo pipefail
PFX="${FLAG_PREFIX:-flag}"
re="${PFX}\{[^}]{1,200}\}"
for t in "$@"; do
  grep -raoE "$re" "$t" 2>/dev/null | sed 's/^/raw: /'
  find "$t" -type f -print0 2>/dev/null | while IFS= read -r -d '' f; do
    strings -el "$f" 2>/dev/null | grep -oE "$re" | sed "s|^|utf16 ${f}: |"
    case "$(file -b "$f")" in
      *gzip*) zcat "$f" 2>/dev/null | grep -aoE "$re" | sed "s|^|gzip ${f}: |" ;;
      *Zip*)  unzip -p "$f" 2>/dev/null | grep -aoE "$re" | sed "s|^|zip ${f}: |" ;;
    esac
  done
done | sort -u
