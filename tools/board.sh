#!/usr/bin/env bash
# セッション間の共有ボード（担当宣言・状態・フラグ一覧）
# usage:
#   tools/board.sh claim   <genre/name> <session名>   担当を宣言（他人が担当中なら失敗）
#   tools/board.sh stuck   <genre/name> <session名> [メモ]  行き詰まり→他セッションが引き取り可
#   tools/board.sh release <genre/name> <session名>   担当を外す
#   tools/board.sh done    <genre/name> <session名>   flag.txt 作成後に完了にする（＝人間の提出待ち）
#   tools/board.sh submitted <genre/name> [ok|ng]     人間が提出した結果を記録（ng なら stuck に戻す）
#   tools/board.sh ask     <genre/name> <session名> "<依頼>"  人間への依頼（OSINT 検索・解釈の確認など）。担当は保持
#   tools/board.sh todo                              未着手と stuck を配点の高い順に（担当が尽きたらここから claim）
#   tools/board.sh copy    <genre/name>              提出用にフラグをクリップボードへ（flag.txt、無ければ recon の候補＝未検証）
#   tools/board.sh show                              ボードとフラグ一覧を表示（hook が毎ターン呼ぶ）
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
board="$root/board.tsv"
lock="$root/.board.lock"
touch "$board"

now() { date '+%H:%M'; }

update() { # $1=chal $2=status $3=session $4=memo
  (
    flock 9
    cur="$(awk -F'\t' -v c="$1" '$1==c' "$board")"
    if [ "$2" = claim ] && [ -n "$cur" ]; then
      st="$(cut -f2 <<<"$cur")"; who="$(cut -f3 <<<"$cur")"
      if [ "$who" != "$3" ] && { [ "$st" = claim ] || [ "$st" = done ] || [ "$st" = submitted ] || [ "$st" = ask ]; }; then
        echo "NG: $1 は $who が $st 中" >&2; exit 1
      fi
    fi
    awk -F'\t' -v c="$1" '$1!=c' "$board" > "$board.tmp"
    [ "$2" = release ] || printf '%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$(now)" "${4:-}" >> "$board.tmp"
    mv "$board.tmp" "$board"
  ) 9>"$lock"
  echo "OK: $1 -> $2 ($3)"
}

show() {
  echo "== 共有ボード ($(now)) =="
  if [ -s "$board" ]; then
    awk -F'\t' '{printf "  [%s] %s  by %s @%s %s\n",$2,$1,$3,$4,$5}' "$board" | sort
  else
    echo "  (担当中の問題なし)"
  fi
  if [ -s "$board" ] && awk -F'\t' '$2=="done"' "$board" | grep -q .; then
    echo "== ★ 提出待ち（人間が CTFd で提出 → tools/board.sh submitted <問題> ok|ng）=="
    awk -F'\t' '$2=="done"{print $1}' "$board" | while read -r c; do
      printf '  %s: %s\n' "$c" "$(head -n1 "$root/challenges/$c/flag.txt" 2>/dev/null)"
    done
  fi
  if [ -s "$board" ] && awk -F'\t' '$2=="ask"{f=1} END{exit !f}' "$board"; then
    echo "== ☎ 人間への依頼（済んだら担当セッションに結果を伝える）=="
    awk -F'\t' '$2=="ask"{printf "  %s (%s @%s): %s\n",$1,$3,$4,$5}' "$board"
  fi
  echo "== 確定フラグ (challenges/*/*/flag.txt) =="
  found=0
  for f in "$root"/challenges/*/*/flag.txt; do
    [ -f "$f" ] || continue; found=1
    rel="${f#"$root"/challenges/}"; printf '  %s: %s\n' "${rel%/flag.txt}" "$(head -n1 "$f")"
  done
  [ "$found" = 1 ] || echo "  (なし)"
  local n; n="$(find "$root/challenges" -mindepth 2 -maxdepth 2 -type d 2>/dev/null | wc -l)"
  echo "== 問題フォルダ数: $n =="
}

todo() { # 未着手（board に無い）と stuck を配点の高い順に
  local d c st memo pts
  for d in "$root"/challenges/*/*/; do
    [ -d "$d" ] || continue
    c="${d#"$root"/challenges/}"; c="${c%/}"
    [ -f "$d/flag.txt" ] && continue
    st="$(awk -F'\t' -v c="$c" '$1==c{print $2}' "$board")"
    memo="$(awk -F'\t' -v c="$c" '$1==c{print $5}' "$board")"
    case "$st" in claim|done|submitted|ask) continue;; esac
    pts="$(grep -m1 -oE '配点: *[0-9]+' "$d/README.md" 2>/dev/null | grep -oE '[0-9]+' || true)"
    printf '%s\t%s\t%s\t%s\n' "${pts:-0}" "$c" "${st:-未着手}" "$memo"
  done | sort -t$'\t' -k1,1nr -k2,2 | awk -F'\t' 'BEGIN{n=0} {n++; printf "  %3s点  %-32s %s %s\n",$1,$2,$3,$4} END{if(!n) print "  (なし)"}'
}

copy_flag() { # 手打ちによる誤答を防ぐ。flag.txt の1行目、無ければ work/recon.txt の最初の候補
  local c="$1" f="$root/challenges/$1/flag.txt" r="$root/challenges/$1/work/recon.txt" v="" src=""
  if [ -s "$f" ]; then
    v="$(head -n1 "$f")"; src="flag.txt"
  elif [ -s "$r" ]; then
    v="$(awk '/^## FLAG 候補/{on=1; next} on && /^#/{exit} on && /^- /{ if ($0 ~ /^- なし/) exit; sub(/^- /, ""); sub(/   ←.*$/, ""); print; exit }' "$r")"
    src="recon の候補（未検証）"
  fi
  [ -n "$v" ] || { echo "NG: $c に flag.txt も recon の候補もありません" >&2; exit 1; }
  if [ -n "${WAYLAND_DISPLAY:-}" ] && command -v wl-copy >/dev/null 2>&1; then printf '%s' "$v" | wl-copy >/dev/null 2>&1; echo "コピーしました"
  elif [ -n "${DISPLAY:-}" ] && command -v xclip >/dev/null 2>&1; then printf '%s' "$v" | xclip -selection clipboard >/dev/null 2>&1; echo "コピーしました"
  elif [ -n "${DISPLAY:-}" ] && command -v xsel >/dev/null 2>&1; then printf '%s' "$v" | xsel --clipboard --input >/dev/null 2>&1; echo "コピーしました"
  else echo "（クリップボードが使えないので、下の行を選択してコピー）"; fi
  echo "$c [$src]: $v"
}

case "${1:-show}" in
  claim|stuck|release) [ $# -ge 3 ] || { echo "usage: $0 $1 <genre/name> <session> [memo]"; exit 1; }; update "$2" "$1" "$3" "${4:-}";;
  done) [ $# -ge 3 ] || { echo "usage: $0 done <genre/name> <session>"; exit 1; }
        [ -f "$root/challenges/$2/flag.txt" ] || { echo "NG: challenges/$2/flag.txt がありません" >&2; exit 1; }
        update "$2" done "$3";;
  submitted) [ $# -ge 2 ] || { echo "usage: $0 submitted <genre/name> [ok|ng]"; exit 1; }
        if [ "${3:-ok}" = ng ]; then update "$2" stuck human "提出したら Incorrect。flag.txt を見直す"
        else update "$2" submitted human "${3:-ok}"; fi;;
  ask) [ $# -ge 4 ] || { echo "usage: $0 ask <genre/name> <session> \"<依頼>\""; exit 1; }; update "$2" ask "$3" "$4";;
  todo) echo "== 未着手・stuck（配点の高い順。上から claim）=="; todo;;
  copy) [ $# -ge 2 ] || { echo "usage: $0 copy <genre/name>"; exit 1; }; copy_flag "$2";;
  show) show;;
  *) echo "unknown: $1"; exit 1;;
esac
