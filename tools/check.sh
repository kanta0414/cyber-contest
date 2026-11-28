#!/usr/bin/env bash
# 必要ツールの有無を一覧表示（リポジトリ直下で実行: bash tools/check.sh）
cd "$(dirname "$0")/.."
export PATH="$HOME/.local/bin:$PATH"
VENV="$HOME/ctf/.venv"   # 正式な venv（AGENTS.md 参照）
miss=0
for c in python3 uv xxd gdb r2 binwalk foremost exiftool steghide stegseek zsteg pngcheck tshark vol \
         hashcat john tesseract zbarimg openvpn burpsuite ghidra jadx pycdc checksec ROPgadget docker claude codex; do
  if command -v "$c" >/dev/null 2>&1; then printf 'OK   %s\n' "$c"; else printf 'MISS %s\n' "$c"; miss=$((miss+1)); fi
done
py=python3; [ -x .venv/bin/python ] && py=.venv/bin/python; [ -x "$VENV/bin/python" ] && py="$VENV/bin/python"
if "$py" -c "import pwn, Crypto, gmpy2, sympy, z3, requests, jwt, pefile, scapy" 2>/dev/null; then
  echo "OK   python libs ($("$py" -V))"
else
  echo "MISS python libs ($py)"; miss=$((miss+1))
fi
echo "--- MISS: $miss"
