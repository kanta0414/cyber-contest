#!/usr/bin/env bash
# Ubuntu 24.04 / WSL2 向け CTF ツール一括導入
set -euo pipefail
sudo apt-get update
sudo apt-get install -y build-essential git tmux jq curl wget unzip p7zip-full file binutils xxd \
  python3 python3-pip python3-venv pipx gdb radare2 ltrace strace \
  binwalk foremost exiftool steghide pngcheck sleuthkit tshark \
  tesseract-ocr zbar-tools hashcat john default-jre ruby-full
command -v docker >/dev/null || sudo apt-get install -y docker.io
command -v npm >/dev/null || sudo apt-get install -y nodejs npm
sudo gem install zsteg || echo 'zsteg のインストールに失敗（Ruby を確認）'
pipx ensurepath
pipx install uv
pipx install volatility3
uv venv .venv && . .venv/bin/activate
uv pip install pwntools pycryptodome gmpy2 sympy z3-solver requests scapy pillow numpy
npm i -g @anthropic-ai/claude-code @openai/codex
docker pull sagemath/sagemath:latest || true
echo "Ghidra / Burp Suite / CyberChef / jadx / ILSpy は公式サイトから手動で入れる"
