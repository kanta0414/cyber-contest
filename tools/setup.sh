#!/usr/bin/env bash
# Kali Linux (rolling, amd64) 向け CTF ツール一括導入。リポジトリ直下で実行する: bash tools/setup.sh
# 必須パッケージが入らなければ止まる。任意のものは失敗しても警告だけ出して続行し、最後に一覧を出す。
set -euo pipefail
cd "$(dirname "$0")/.."

FAILED=()
try() { "$@" || { echo "WARN: 失敗: $*" >&2; FAILED+=("$*"); }; }

# KALI_MIRROR_LIST=<sources.list 形式のファイル> を渡すと、その回だけそのミラーを使う（システム設定は変えない）
APT=(apt-get)
if [ -n "${KALI_MIRROR_LIST:-}" ]; then
  parts="$(dirname "$KALI_MIRROR_LIST")/parts.d"; mkdir -p "$parts"
  APT=(apt-get -o "Dir::Etc::SourceList=$KALI_MIRROR_LIST" -o "Dir::Etc::SourceParts=$parts")
  echo "apt ミラー: $(grep -o 'http[^ ]*' "$KALI_MIRROR_LIST" | head -1)"
fi

sudo "${APT[@]}" update

# --- 必須（Kali の実パッケージ名。exiftool は仮想パッケージなので libimage-exiftool-perl） ---
sudo "${APT[@]}" install -y \
  build-essential git tmux jq curl wget unzip p7zip-full file binutils xxd \
  python3 python3-pip python3-venv python3-dev pipx libgmp-dev libmpfr-dev libmpc-dev \
  gdb radare2 ltrace strace \
  binwalk foremost libimage-exiftool-perl steghide stegseek pngcheck sleuthkit tshark \
  tesseract-ocr zbar-tools hashcat john default-jre ruby-full \
  nodejs npm

# --- 任意（大きい / 無くても戦える） ---
# reveng: 独自プロトコルの CRC パラメータ（幅・多項式・初期値・反転）をサンプルから推定する（11/29 c25 で不足）
#   apt に無い環境では警告だけ出る。そのときは下の crcbeagle を使う
for p in ghidra jadx cyberchef seclists gobuster docker.io wine64 mono-devel reveng; do
  try sudo "${APT[@]}" install -y "$p"
done
if command -v docker >/dev/null; then
  try sudo systemctl enable --now docker
  id -nG | grep -qw docker || try sudo usermod -aG docker "$USER"   # 反映は再ログイン後
fi

try sudo gem install zsteg

# --- Python 系 ---
pipx ensurepath
export PATH="$HOME/.local/bin:$PATH"
command -v uv >/dev/null || pipx install uv
command -v vol >/dev/null || try pipx install volatility3   # Kali の apt には無い

# 正式な venv は ~/ctf/.venv（11/28 構築済み: pwntools, pycryptodome, gmpy2, z3, angr, volatility3 など）。
# それが無い場合だけリポジトリ直下に作る。
if [ ! -x "$HOME/ctf/.venv/bin/python" ] && [ ! -d .venv ]; then
  uv venv --python 3.12 .venv || uv venv --python python3 .venv
  VIRTUAL_ENV="$PWD/.venv" uv pip install --python .venv/bin/python \
    pwntools pycryptodome gmpy2 sympy z3-solver requests scapy pillow numpy pyjwt pefile
fi
# CRC の推定・計算（crcbeagle: サンプルから CRC 設定を探す、crcmod: 任意パラメータの CRC 計算）。11/29 c25 で不足
if [ -x "$HOME/ctf/.venv/bin/python" ]; then
  try uv pip install --python "$HOME/ctf/.venv/bin/python" crcbeagle crcmod
fi
# pyc の逆コンパイル用に別バージョンの Python も用意（作成元と同じ版で読む必要がある）
try uv python install 3.8 3.10 3.11 3.13

# --- AI CLI（claude は既に入っていれば触らない） ---
command -v claude >/dev/null || try sudo npm i -g @anthropic-ai/claude-code
command -v codex  >/dev/null || try sudo npm i -g @openai/codex

# SageMath は重い（apt でも数GB）。必要になったら: docker pull sagemath/sagemath:latest
echo
echo "Burp Suite は Kali 標準搭載。pycdc は必要になったら github.com/zrax/pycdc をビルド。"
if [ ${#FAILED[@]} -gt 0 ]; then
  echo "失敗した任意項目:"; printf '  - %s\n' "${FAILED[@]}"
fi
echo "完了。新しいシェルを開くか 'source .venv/bin/activate' してから tools/check.sh を実行。"
