#!/usr/bin/env bash
# CTFd の取り込みを「人間がブラウザのコンソールに貼る」方式で行うためのスニペットを作る（Claude 不要）。
# tmux の CLI セッションは Claude の内蔵ブラウザを持たないので、本番の取り込みはこの方式を基本にする。
#
#   bash tools/ctfd-console.sh     → スニペットを notes/ctfd/console-snippet.js に書き、クリップボードへコピー
#     取り込み済みの問題（README.md に CTFd id がある問題）は自動で除外する＝2回目以降は差分だけ
#   1. CTFd にログインしたタブで Ctrl+Shift+J（Chrome）/ Ctrl+Shift+K（Firefox）→ コンソール
#   2. 初回だけ、貼り付け保護の案内が出たら「allow pasting」と入力して Enter
#   3. Ctrl+V → Enter。完了すると件数が表示され、zip が ~/ダウンロード に保存される
#   4. bash tools/ctfd-sync.sh   （zip を展開して challenges/ と scope.txt に取り込む）
# 使う API は GET だけ（ctfd-export.js 参照）。フラグ送信・ヒント解除は呼ばない。
set -euo pipefail
cd "$(dirname "$0")/.."
ids="$(bash tools/ctfd-sync.sh --ids)"
mkdir -p notes/ctfd
out="notes/ctfd/console-snippet.js"
{
  printf 'window.__CTFD_SKIP = %s;\n' "$ids"
  printf 'await '
  grep -v '^//' tools/ctfd-export.js   # 先頭のコメント行を除き、(async () => {...})(); を await する
} > "$out"
n="$(printf '%s' "$ids" | tr -cd ',' | wc -c)"; [ "$ids" = "[]" ] && skipn=0 || skipn=$((n + 1))
if [ -n "${WAYLAND_DISPLAY:-}" ] && command -v wl-copy >/dev/null 2>&1; then wl-copy < "$out" >/dev/null 2>&1; c=1
elif [ -n "${DISPLAY:-}" ] && command -v xclip >/dev/null 2>&1; then xclip -selection clipboard < "$out" >/dev/null 2>&1; c=1
elif [ -n "${DISPLAY:-}" ] && command -v xsel >/dev/null 2>&1; then xsel --clipboard --input < "$out" >/dev/null 2>&1; c=1
else c=0; fi
echo "スニペット: $out（取り込み済み $skipn 問は除外）"
if [ "$c" = 1 ]; then echo "クリップボードにコピーしました → CTFd のタブのコンソールに貼って Enter"
else echo "クリップボードが使えません → cat $out の中身をコンソールに貼る（または sudo apt install xclip）"; fi
echo "そのあと: bash tools/ctfd-sync.sh"
