#!/usr/bin/env bash
# 必要ツールの有無を一覧表示
for c in python3 uv xxd gdb r2 binwalk foremost exiftool steghide zsteg tshark vol hashcat john tesseract zbarimg docker claude codex; do
  if command -v "$c" >/dev/null 2>&1; then printf 'OK   %s\n' "$c"; else printf 'MISS %s\n' "$c"; fi
done
python3 -c "import pwn, Crypto, gmpy2, z3" 2>/dev/null && echo "OK   python libs" || echo "MISS python libs (.venv を有効化したか確認)"
