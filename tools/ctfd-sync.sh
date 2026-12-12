#!/usr/bin/env bash
# CTFd 取り込みの後半を1コマンドで行う（Claude が ctfd-export.js を実行した直後に呼ぶ）
#   1. ~/ダウンロード に ctfd-bundle-*.zip が保存されるのを待つ（最大 180 秒。保存ダイアログが出たら人間が「保存」を押す）
#   2. zip を作業用フォルダに展開し、import-ctfd.py --add-scope で challenges/ と scope.txt に取り込む
#   3. 使い終わった zip を notes/ctfd/ に移す（gitignore 済み）
# usage:
#   bash tools/ctfd-sync.sh          取り込み
#   bash tools/ctfd-sync.sh --ids    取り込み済みの CTFd id を JSON 配列で出す（window.__CTFD_SKIP に入れて新規問題だけ取る）
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
dl="${CTFD_DOWNLOADS:-$HOME/ダウンロード}"

if [ "${1:-}" = "--ids" ]; then
  ids="$(grep -h -o -E '^- CTFd id: [0-9]+' "$root"/challenges/*/*/README.md 2>/dev/null | grep -o -E '[0-9]+$' | sort -n | paste -sd, || true)"
  echo "[$ids]"
  exit 0
fi

since="$(date +%s)"; since=$((since - 600))   # 直近10分以内に保存された zip だけを対象にする
pick() {
  for f in $(ls -t "$dl"/ctfd-bundle-*.zip 2>/dev/null || true); do
    [ "$(stat -c %Y "$f")" -ge "$since" ] && { echo "$f"; return; }
  done
}
deadline=$((SECONDS + 180))
bundle=""
while [ $SECONDS -lt $deadline ]; do
  bundle="$(pick)"
  # ブラウザは一時名で書いてから改名するので、名前が見えて zip として読めれば完了とみなす
  # （ほかのダウンロードの一時ファイルは見ない。止まった一時ファイルに巻き込まれないため）
  if [ -n "$bundle" ] && python3 -I -c 'import sys,zipfile; zipfile.ZipFile(sys.argv[1]).testzip()' "$bundle" 2>/dev/null; then
    break
  fi
  bundle=""; sleep 2
done
if [ -z "$bundle" ]; then
  echo "NG: 180秒待っても ctfd-bundle-*.zip が $dl に保存されませんでした（ブラウザの保存ダイアログを確認）" >&2
  stalled="$(find "$dl" -maxdepth 1 \( -name '.org.chromium.Chromium.*' -o -name '.com.google.Chrome.*' -o -name '*.crdownload' \) -newermt '-10 minutes' 2>/dev/null)"
  [ -z "$stalled" ] || printf '途中で止まったダウンロードの一時ファイル:\n%s\n→ ブラウザ画面を前面に出してから ctfd-export.js をやり直す\n' "$stalled" >&2
  exit 1
fi

work="$(mktemp -d "$dl/.ctfd-import.XXXXXX")"
trap 'rm -rf "$work"' EXIT
python3 -I - "$bundle" "$work" <<'EOF'
import os, sys, zipfile
z = zipfile.ZipFile(sys.argv[1])
for n in z.namelist():
    b = os.path.basename(n)
    if b and not b.startswith(".") and b == n:          # フォルダ付き・隠しファイルは無視（展開先の外に書かない）
        with open(os.path.join(sys.argv[2], b), "wb") as f:
            f.write(z.read(n))
EOF

echo "取り込み: $bundle"
python3 -I "$root/tools/import-ctfd.py" "$work/ctfd-export.json" --downloads "$work" --add-scope
mkdir -p "$root/notes/ctfd"
mv "$bundle" "$root/notes/ctfd/"
echo "完了。次は /triage"
