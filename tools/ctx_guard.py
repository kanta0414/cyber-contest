#!/usr/bin/env python3
"""PostToolUse hook: 文脈の大きさを見張り、大きくなったら Claude に引き継ぎを促す。

transcript の最後の usage（入力 + キャッシュ書き込み + キャッシュ読み込み + 出力）を文脈の大きさとする。
120k で注意、150k で「引き継ぎを書いて終われ」を additionalContext で返す。同じ段階の注意は 10k 増えるまで繰り返さない。
サブエージェントのツール呼び出しでは transcript_path が本体のままなので、agent_id から本人の記録を読む:
  <transcript_path から .jsonl を除いたもの>/subagents/agent-<agent_id>.jsonl
何かに失敗しても作業は止めない（常に終了コード 0）。
"""
import json
import os
import sys
import tempfile

WARN = 120_000
STOP = 150_000
REPEAT = 10_000


def context_size(path):
    """末尾から読み、最後の usage を持つ行の合計を返す。無ければ None。"""
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        for chunk in (256 * 1024, 4 * 1024 * 1024):
            f.seek(max(0, size - chunk))
            for line in reversed(f.read().split(b"\n")):
                if b'"usage"' not in line:
                    continue
                try:
                    d = json.loads(line)
                    u = d["message"]["usage"]
                    total = sum(int(u.get(k) or 0) for k in (
                        "input_tokens", "cache_creation_input_tokens",
                        "cache_read_input_tokens", "output_tokens"))
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                # 本体の記録に混じるサブエージェントの行は数えない
                if d.get("isSidechain") and "/subagents/" not in path:
                    continue
                if total:
                    return total
            if chunk >= size:
                break
    return None


def message(n, worker):
    k = n // 1000
    if n >= STOP:
        end = ("3行の報告を返して終わる（2問目に進まない）。" if worker
               else "人間に報告してターンを終える。司令塔なら「司令塔を交代: 新しいセッションで /dispatch 再開」と伝える。"
               "それ以外の作業なら、残りを絞って区切りのよいところで報告する。")
        return (f"[ctx_guard] 文脈が {k}k です（上限 150k）。新しい調査を始めないでください。"
                "いま問題を解いているなら、notes.md の末尾に「## 引き継ぎ」（現状・試したこと（結果）・次の一手）を書き、"
                "tools/board.sh stuck（解けていれば done）を実行してから、" + end)
    return (f"[ctx_guard] 文脈が {k}k です（150k で引き継ぎ）。長い出力は head / grep で絞り、"
            "区切りがよければ notes.md に現状と次の一手を書いてください。")


def main():
    data = json.load(sys.stdin)
    path = data.get("transcript_path") or ""
    agent = data.get("agent_id") or ""
    if agent:
        path = os.path.join(path.removesuffix(".jsonl"), "subagents", f"agent-{os.path.basename(agent)}.jsonl")
    if not os.path.isfile(path):
        return
    n = context_size(path)
    if n is None:
        return
    state_dir = os.path.join(tempfile.gettempdir(), f"ctx_guard-{os.getuid()}")
    state = os.path.join(state_dir, os.path.basename(f"{data.get('session_id', 'x')}-{agent or 'main'}"))
    if n < WARN:
        if os.path.exists(state):  # 圧縮などで小さくなったら数え直す
            os.remove(state)
        return
    level = 2 if n >= STOP else 1
    try:
        with open(state) as f:
            last_level, last_n = (int(x) for x in f.read().split())
    except (OSError, ValueError):
        last_level, last_n = 0, 0
    if level <= last_level and n - last_n < REPEAT:
        return
    os.makedirs(state_dir, mode=0o700, exist_ok=True)
    with open(state, "w") as f:
        f.write(f"{level} {n}")
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PostToolUse",
        "additionalContext": message(n, bool(agent)),
    }}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # hook の不具合で作業を止めない
        print(f"ctx_guard: {e}", file=sys.stderr)
