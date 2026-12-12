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
#   tools/board.sh memo    <genre/name> "<メモ>"     状態・担当を変えずに memo にタグを足す（検証役の「検証済み」など）
#   tools/board.sh brief                             作業中・★・☎・件数だけの要約（UserPromptSubmit の hook が呼ぶ）
#   tools/board.sh show                              ボードとフラグ一覧を表示（SessionStart の hook と人間）
#   tools/board.sh drop    <genre/name> ["理由"]      人間が「捨てる」と決めた問題（todo に出さず claim も拒否。戻すのは release）
# memo の「分類器で停止(n)」「不正解(n)」は、状態を変えても引き継ぐ（release で消える）
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
board="$root/board.tsv"
lock="$root/.board.lock"
touch "$board"

now() { date '+%H:%M'; }

label() { # 「問題名」配点。CTFd の画面と照合できるように（README の1行目「# 名前 (ジャンル)」と「配点: n」から）
  local r="$root/challenges/$1/README.md" t p
  [ -f "$r" ] || return 0
  t="$(sed -n '1s/^# *//; 1s/ *([^()]*)$//p' "$r")"
  p="$(grep -m1 -oE '配点: *[0-9]+' "$r" | grep -oE '[0-9]+' || true)"
  printf '「%s」%s点' "$t" "${p:-?}"
}

update() { # $1=chal $2=status $3=session $4=memo
  (
    flock 9
    cur="$(awk -F'\t' -v c="$1" '$1==c' "$board")"
    if [ "$2" = claim ] && [ "$(cut -f2 <<<"$cur")" = drop ]; then echo "NG: $1 は drop（捨てる）。戻すなら release" >&2; exit 1; fi
    if [ "$2" = claim ] && [ -n "$cur" ]; then
      st="$(cut -f2 <<<"$cur")"; who="$(cut -f3 <<<"$cur")"
      if [ "$who" != "$3" ] && { [ "$st" = claim ] || [ "$st" = done ] || [ "$st" = submitted ] || [ "$st" = ask ]; }; then
        echo "NG: $1 は $who が $st 中" >&2; exit 1
      fi
    fi
    memo="${4:-}"; old="$(cut -f5- <<<"$cur")"
    for tag in '分類器で停止' '不正解'; do # 回数のタグは、新しい memo に無ければ前の行から引き継ぐ
      t="$(grep -oE "$tag\([0-9]+\)" <<<"$old" | head -n1 || true)"
      if [ -n "$t" ] && [[ "$memo" != *"$tag("* ]]; then memo="${memo:+$memo }$t"; fi
    done
    awk -F'\t' -v c="$1" '$1!=c' "$board" > "$board.tmp"
    [ "$2" = release ] || printf '%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$(now)" "$memo" >> "$board.tmp"
    mv "$board.tmp" "$board"
  ) 9>"$lock"
  echo "OK: $1 -> $2 ($3)"
}

add_memo() { # $1=chal $2=text 。行の順番・状態・担当・時刻は変えない
  (
    flock 9
    awk -F'\t' -v c="$1" '$1==c{f=1} END{exit !f}' "$board" || { echo "NG: $1 は board にありません" >&2; exit 1; }
    awk -F'\t' -v OFS='\t' -v c="$1" -v m="${2//[$'\t\n']/ }" '$1==c && !index($5,m){$5=($5=="" ? m : $5 " " m)} {print}' "$board" > "$board.tmp"
    mv "$board.tmp" "$board"
  ) 9>"$lock"
  echo "OK: $1 memo += $2"
}

verified() { # memo に「検証済み」があれば表示用のタグを出す
  if awk -F'\t' -v c="$1" '$1==c && index($5,"検証済み"){f=1} END{exit !f}' "$board"; then printf '  [検証済み]'; fi
}

elapsed() { # $1=HH:MM からの経過分
  local h="${1%:*}" m="${1#*:}" n; n="$(date '+%H %M')"
  [[ "$1" =~ ^[0-9]{2}:[0-9]{2}$ ]] || { echo '?'; return; }
  echo $(( ((10#${n% *}*60 + 10#${n#* }) - (10#$h*60 + 10#$m) + 1440) % 1440 ))
}

brief() { # 毎ターンの hook 用。問題の中身やフラグ一覧は出さない
  local c st who at memo model total nok=0 nwork=0 nstar=0 nask=0 nstuck=0 work="" star="" ask=""
  while IFS=$'\t' read -r c st who at memo; do
    [ -n "$c" ] || continue
    # タブ区切りの read は空の欄を詰めるが、空になり得るのは末尾の memo だけ
    case "$st" in
      claim) nwork=$((nwork+1)); model="$(grep -oE 'model=[A-Za-z0-9._-]+' <<<"$memo" | head -n1 || true)"
             work+="  $c $who $(elapsed "$at")分${model:+ ${model#model=}}"$'\n';;
      done) nstar=$((nstar+1)); star+="  $c $(label "$c"): $(head -n1 "$root/challenges/$c/flag.txt" 2>/dev/null)$(verified "$c")"$'\n';;
      ask) nask=$((nask+1)); ask+="  $c $(label "$c") ($who @$at): $memo"$'\n';;
      stuck) nstuck=$((nstuck+1));;
      submitted) if [ "$memo" = ok ] || [[ "$memo" == "ok "* ]]; then nok=$((nok+1)); fi;;
    esac
  done < "$board"
  total="$(find "$root/challenges" -mindepth 2 -maxdepth 2 -type d 2>/dev/null | wc -l)"
  echo "== board $(now)  正解 $nok/$total  作業中 $nwork  ★$nstar  ☎$nask  stuck $nstuck =="
  [ -z "$work" ] || printf '作業中:\n%s' "$work"
  [ -z "$star" ] || printf '★ 提出待ち:\n%s' "$star"
  [ -z "$ask" ] || printf '☎ 人間への依頼:\n%s' "$ask"
}

show() {
  echo "== 共有ボード ($(now)) =="
  if [ -s "$board" ]; then
    sort -t$'\t' -k2,2 -k1,1 "$board" | while IFS=$'\t' read -r c st who at memo; do
      printf '  [%s] %s %s  by %s @%s %s\n' "$st" "$c" "$(label "$c")" "$who" "$at" "$memo"
    done
  else
    echo "  (担当中の問題なし)"
  fi
  if [ -s "$board" ] && awk -F'\t' '$2=="done"' "$board" | grep -q .; then
    echo "== ★ 提出待ち（人間が CTFd で提出 → tools/board.sh submitted <問題> ok|ng）=="
    awk -F'\t' '$2=="done"{print $1}' "$board" | while read -r c; do
      printf '  %s %s: %s%s\n' "$c" "$(label "$c")" "$(head -n1 "$root/challenges/$c/flag.txt" 2>/dev/null)" "$(verified "$c")"
    done
  fi
  if [ -s "$board" ] && awk -F'\t' '$2=="ask"{f=1} END{exit !f}' "$board"; then
    echo "== ☎ 人間への依頼（済んだら担当セッションに結果を伝える）=="
    awk -F'\t' -v OFS='\t' '$2=="ask"{print $1,$3,$4,$5}' "$board" | while IFS=$'\t' read -r c who at memo; do
      printf '  %s %s (%s @%s): %s\n' "$c" "$(label "$c")" "$who" "$at" "$memo"
    done
  fi
  echo "== 確定フラグ (challenges/*/*/flag.txt) =="
  found=0
  for f in "$root"/challenges/*/*/flag.txt; do
    [ -f "$f" ] || continue; found=1
    rel="${f#"$root"/challenges/}"; rel="${rel%/flag.txt}"
    printf '  %s %s: %s\n' "$rel" "$(label "$rel")" "$(head -n1 "$f")"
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
    st="$(awk -F'\t' -v c="$c" '$1==c{print $2}' "$board")"
    # flag.txt があっても stuck（提出して Incorrect）は出し直しの対象
    if [ -f "$d/flag.txt" ] && [ "$st" != stuck ]; then continue; fi
    memo="$(awk -F'\t' -v c="$c" '$1==c{print $5}' "$board")"
    case "$st" in claim|done|submitted|ask|drop) continue;; esac
    pts="$(grep -m1 -oE '配点: *[0-9]+' "$d/README.md" 2>/dev/null | grep -oE '[0-9]+' || true)"
    printf '%s\t%s\t%s\t%s\t%s\n' "${pts:-0}" "$c" "${st:-未着手}" "$memo" "$(label "$c")"
  done | sort -t$'\t' -k1,1nr -k2,2 | awk -F'\t' 'BEGIN{n=0} {n++; printf "  %3s点  %-32s %s %s %s\n",$1,$2,$5,$3,$4} END{if(!n) print "  (なし)"}'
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
        if [ "${3:-ok}" = ng ]; then
          n="$(awk -F'\t' -v c="$2" '$1==c{print $5}' "$board" | grep -oE '不正解\([0-9]+\)' | grep -oE '[0-9]+' | head -n1 || true)"
          update "$2" stuck human "提出したら Incorrect。flag.txt を見直す 不正解($(( ${n:-0} + 1 )))"
        else update "$2" submitted human "${3:-ok}"; fi;;
  ask) [ $# -ge 4 ] || { echo "usage: $0 ask <genre/name> <session> \"<依頼>\""; exit 1; }; update "$2" ask "$3" "$4";;
  todo) echo "== 未着手・stuck（配点の高い順。上から claim）=="; todo;;
  copy) [ $# -ge 2 ] || { echo "usage: $0 copy <genre/name>"; exit 1; }; copy_flag "$2";;
  drop) [ $# -ge 2 ] || { echo "usage: $0 drop <genre/name> [理由]"; exit 1; }; update "$2" drop human "${3:-}";;
  memo) [ $# -ge 3 ] || { echo "usage: $0 memo <genre/name> \"<メモ>\""; exit 1; }; add_memo "$2" "$3";;
  brief) brief;;
  show) show;;
  *) echo "unknown: $1"; exit 1;;
esac
