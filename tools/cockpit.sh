#!/usr/bin/env bash
# 人間用の提出画面。LLM を使わず、board.tsv・flag.txt・notes/usage.txt を 10 秒ごとに表示する。
#   bash tools/cockpit.sh          常駐（キーの後は番号と Enter）
#   bash tools/cockpit.sh --once   1回だけ表示して終わる
# キー: c<n> コピー  o<n> 正解  x<n> 不正解  r CTFd と同期  q 終了
# 記録とコピーは board.sh（copy / submitted）を呼ぶだけ。番号は起動中は変わらない。
set -uo pipefail   # -e は使わない: 1つの操作の失敗で画面を閉じない
root="$(cd "$(dirname "$0")/.." && pwd)"
board="$root/board.tsv"
usage_file="$root/notes/usage.txt"

declare -A star_no=() star_of=() ask_no=() now_star=()
next_star=0 next_ask=0
msg=""

label() { # README の1行目「# 名前 (ジャンル)」と「配点: n」
  local r="$root/challenges/$1/README.md" t p
  [ -f "$r" ] || return 0
  t="$(sed -n '1s/^# *//; 1s/ *([^()]*)$//p' "$r")"
  p="$(grep -m1 -oE '配点: *[0-9]+' "$r" | grep -oE '[0-9]+' || true)"
  printf '「%s」%s点' "$t" "${p:-?}"
}

field() { grep -oE "(^| )$1=[^ ]+" <<<"$2" | head -n1 | cut -d= -f2-; }

elapsed() {
  local n; n="$(date '+%H %M')"
  [[ "$1" =~ ^[0-9]{2}:[0-9]{2}$ ]] || { echo '?'; return; }
  echo $(( ((10#${n% *}*60 + 10#${n#* }) - (10#${1%:*}*60 + 10#${1#*:}) + 1440) % 1440 ))
}

render() {
  local c st who at memo u="" v nok=0 nwork=0 total flag mark model out_star="" out_ask="" work="" nstar=0 nask=0
  now_star=()
  while IFS=$'\t' read -r c st who at memo; do
    [ -n "$c" ] || continue
    case "$st" in
      done)
        [ -n "${star_no[$c]:-}" ] || { next_star=$((next_star+1)); star_no[$c]=$next_star; star_of[$next_star]=$c; }
        now_star[$c]=1; nstar=$((nstar+1))
        flag="$(head -n1 "$root/challenges/$c/flag.txt" 2>/dev/null)"
        mark=""; [[ "$memo" == *検証済み* ]] && mark="  [検証済み]"
        out_star+="★${star_no[$c]} $c $(label "$c")  $flag$mark"$'\n';;
      ask)
        [ -n "${ask_no[$c]:-}" ] || { next_ask=$((next_ask+1)); ask_no[$c]=$next_ask; }
        nask=$((nask+1))
        out_ask+="☎${ask_no[$c]} $c $(label "$c"): $memo"$'\n';;
      claim)
        nwork=$((nwork+1)); model="$(field model "$memo")"
        work+="${work:+ / }$c $who${model:+ $model} $(elapsed "$at")分";;
      submitted) [[ "$memo" == ok || "$memo" == "ok "* ]] && nok=$((nok+1));;
    esac
  done < <(cat "$board" 2>/dev/null)
  total="$(find "$root/challenges" -mindepth 2 -maxdepth 2 -type d 2>/dev/null | wc -l)"

  # notes/usage.txt の最後の行: "HH:MM 5h=44 target=40 reset=14:00 week=21 ctx=35k"
  [ -s "$usage_file" ] && u="$(tail -n1 "$usage_file")"
  local head_u="使用量: 未記録"
  if [ -n "$u" ]; then
    v="$(field 5h "$u")"
    if [ -n "$v" ]; then
      head_u="5h $v%"
      v="$(field target "$u")"; [ -n "$v" ] && head_u+="（目安 $v%）"
      v="$(field reset "$u")"; [ -n "$v" ] && head_u+=" 回復 $v"
      v="$(field week "$u")"; [ -n "$v" ] && head_u+=" 週 $v%"
      v="$(field ctx "$u")"; [ -n "$v" ] && head_u+=" 司令塔 $v"
      head_u+=" (${u%% *} 時点)"
    else
      head_u="$u"
    fi
  fi
  echo "== $(date '+%H:%M')  $head_u  正解 $nok/$total  作業中 $nwork  ★$nstar  ☎$nask =="
  printf '%s%s' "$out_star" "$out_ask"
  echo "作業中: ${work:-なし}"
  echo "キー: c<n> コピー  o<n> 正解  x<n> 不正解  r 同期  q 終了（番号の後に Enter）"
  [ -z "$msg" ] || printf -- '--\n%s\n' "$msg"
}

act() { # $1=c|o|x $2=番号
  local c="${star_of[$2]:-}"
  if [ -z "$c" ] || [ -z "${now_star[$c]:-}" ]; then msg="★$2 はありません"; return; fi
  case "$1" in
    c) msg="$(bash "$root/tools/board.sh" copy "$c" 2>&1)";;
    o) msg="★$2 正解を記録: $(bash "$root/tools/board.sh" submitted "$c" ok 2>&1)";;
    x) msg="★$2 不正解を記録: $(bash "$root/tools/board.sh" submitted "$c" ng 2>&1)";;
  esac
}

sync_ctfd() { # 取り込みスニペットをコピー → 人間がコンソールで実行 → 取り込み
  local a
  echo; bash "$root/tools/ctfd-console.sh"
  read -r -p "CTFd のコンソールで実行したら Enter（やめるときは n と Enter）: " a || return
  [ -z "$a" ] || { msg="同期をやめました"; return; }
  trap ':' INT     # Ctrl+C は取り込みだけを止め、cockpit は残す
  bash "$root/tools/ctfd-sync.sh" 2>&1 | tail -n 15
  local rc=${PIPESTATUS[0]}
  trap - INT
  read -r -p "Enter で戻る: " a || true
  if [ "$rc" = 0 ]; then msg="同期しました"; else msg="同期に失敗しました (rc=$rc)"; fi
}

if [ "${1:-}" = --once ]; then render; exit 0; fi

while :; do
  screen="$(render)"          # サブシェルなので番号の割り当てが残らない
  render > /dev/null          # 番号を親シェルに確定させる
  printf '\033[H\033[2J%s\n' "$screen"
  msg_shown="$msg"
  key=""
  IFS= read -rsn1 -t 10 key; rc=$?
  if [ $rc -gt 128 ]; then continue; fi   # 10 秒経過 → 更新
  [ $rc = 0 ] || break                    # 入力が閉じた
  [ -z "$msg_shown" ] || msg=""
  case "$key" in
    q) break;;
    r) sync_ctfd;;
    c|o|x)
      printf '%s' "$key"
      num=""; read -r num || break
      if [[ "$num" =~ ^[0-9]+$ ]]; then act "$key" "$((10#$num))"; else msg="番号を入れてください（例: ${key}1）"; fi;;
  esac
done
