#!/usr/bin/env bash
# 本番用 tmux レイアウトを1コマンドで作る。
#   bash tools/tmux-start.sh            S1〜S3 を Sonnet で起動
#   N=4 bash tools/tmux-start.sh        S4 も起動（上位プランのとき）
#   MODEL=opus bash tools/tmux-start.sh 既定モデルを変える
#   EFFORT=high bash tools/tmux-start.sh 考える深さを変える（low/medium/high/xhigh/max。既定 medium）
#   PMODE=manual bash tools/tmux-start.sh 権限モードを変える（既定 auto: 承認待ちで止まらない。deny と scope_guard は効く）
#   NOCLAUDE=1 bash tools/tmux-start.sh 窓だけ作る（テスト用）
# 窓 cockpit: 左=シェル（VPN は sudo が要るので人間がここで起動）、右=ボードの自動更新（提出待ち・☎依頼・未着手）
# 窓 S1..S4: Claude セッション。承認待ちなどでベルが鳴った窓はステータス行に ! が付く
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"; S="${SESSION:-ctf}"; MODEL="${MODEL:-sonnet}"; N="${N:-3}"
EFFORT="${EFFORT:-medium}"; PMODE="${PMODE:-auto}"
if tmux has-session -t "$S" 2>/dev/null; then echo "tmux セッション $S は既にある → tmux attach -t $S"; exit 0; fi

tmux new-session -d -s "$S" -n cockpit -c "$ROOT" -x 220 -y 50
tmux set-option -t "$S" bell-action any >/dev/null
tmux set-option -t "$S" visual-bell off >/dev/null
tmux send-keys -t "$S:cockpit" "echo 'VPN: bash ~/ctf/vpn/connect.sh（tmux の vpn セッション。Ctrl-b d で戻る）| 取り込み: bash tools/ctfd-console.sh → ブラウザのコンソールに貼る → bash tools/ctfd-sync.sh | 提出: bash tools/board.sh copy <問題> → 提出 → bash tools/board.sh submitted <問題> ok|ng'" C-m
tmux split-window -h -t "$S:cockpit" -c "$ROOT" \
  "while :; do clear; bash tools/board.sh show; bash tools/board.sh todo | head -20; sleep 15; done"
tmux select-pane -t "$S:cockpit.0"

for i in $(seq 1 "$N"); do
  w="S$i"
  tmux new-window -t "$S" -n "$w" -c "$ROOT"
  tmux set-window-option -t "$S:$w" monitor-bell on >/dev/null
  if [ -z "${NOCLAUDE:-}" ]; then
    # 本番中に Claude Code が自動更新されて挙動が変わらないようにする（このセッションの環境変数だけ）
    tmux send-keys -t "$S:$w" "DISABLE_AUTOUPDATER=1 claude --model $MODEL --effort $EFFORT --permission-mode $PMODE" C-m
  fi
done
tmux select-window -t "$S:cockpit"
echo "作成しました → tmux attach -t $S   （窓の移動: Ctrl-b 0〜$N）"
