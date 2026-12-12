#!/usr/bin/env python3
"""台帳（ledger）: 会話の記録から usage の数字だけを集計する。

読むのは assistant の行の message.usage（input / cache_creation / cache_read / output）、
message.id、timestamp、message.model と、サブエージェントの .meta.json の agentType・model だけ。
会話の本文・ツールの出力・指示文は読まないし、表示もしない（分類器への配慮。DESIGN-v5 §4.5）。

使い方:
  ~/ctf/.venv/bin/python -I tools/ledger.py                 # 全部の会話を1行ずつ
  ~/ctf/.venv/bin/python -I tools/ledger.py --since 2026-11-29T10:00 --kind sub
  ~/ctf/.venv/bin/python -I tools/ledger.py --summary       # 中央値 / p25 / p75
  ~/ctf/.venv/bin/python -I tools/ledger.py --tsv > x.tsv   # 機械向け

列:
  start  起動時の文脈（最初の呼び出しの input + cache_creation + cache_read）
  last   最後の呼び出しの文脈
  calls  API 呼び出しの回数（message.id で重複を除く）
  ieq    入力換算の合計（input×1 + cache書き込み×1.25 + cache読み×0.1 + output×5）
  reread 起動時の文脈を2回目以降の呼び出しで読み直した費用の割合（start×0.1×(calls−1) ÷ ieq）
"""
import argparse
import datetime as dt
import glob
import json
import os
import statistics
import sys

PROJ = os.path.expanduser("~/.claude/projects/-home-kanta--------cyber-contest")
W_IN, W_CW, W_CR, W_OUT = 1.0, 1.25, 0.1, 5.0
USAGE_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def parse_time(s):
    """ISO 時刻を UTC の aware datetime にする。タイムゾーンが無ければ手元の時刻とみなす。"""
    s = s.strip().replace("Z", "+00:00")
    if len(s) == 10:
        s += "T00:00"
    t = dt.datetime.fromisoformat(s)
    if t.tzinfo is None:
        t = t.astimezone()
    return t.astimezone(dt.timezone.utc)


def read_meta(path):
    """サブエージェントの meta.json から agentType と model だけを取る（description は読まない）。"""
    m = path[: -len(".jsonl")] + ".meta.json"
    try:
        with open(m, encoding="utf-8") as f:
            d = json.load(f)
        return str(d.get("agentType") or "-"), str(d.get("model") or "")
    except (OSError, ValueError):
        return "-", ""


def scan(path):
    """1つの会話の呼び出しを [(時刻, usage dict, model)] で返す。usage 以外は捨てる。"""
    calls = {}  # message.id -> [time, usage, model]
    order = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"usage"' not in line:  # 速くするため。本文は解析しない
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("type") != "assistant":
                continue
            msg = d.get("message")
            if not isinstance(msg, dict):
                continue
            u = msg.get("usage")
            if not isinstance(u, dict):
                continue
            nums = {k: int(u.get(k) or 0) for k in USAGE_KEYS}
            if not any(nums.values()):
                continue  # 合成メッセージ（usage が全部0）
            mid = msg.get("id") or d.get("requestId") or d.get("uuid")
            ts = d.get("timestamp") or ""
            model = str(msg.get("model") or "")
            if mid in calls:
                prev = calls[mid][1]
                # 同じ呼び出しの複数ブロック。出力は大きい方（最後の値）を使う
                prev["output_tokens"] = max(prev["output_tokens"], nums["output_tokens"])
            else:
                calls[mid] = [ts, nums, model]
                order.append(mid)
    return [calls[m] for m in order]


def summarize(path, kind):
    calls = scan(path)
    if not calls:
        return None
    ctx = [c[1]["input_tokens"] + c[1]["cache_creation_input_tokens"] + c[1]["cache_read_input_tokens"] for c in calls]
    tot = {k: sum(c[1][k] for c in calls) for k in USAGE_KEYS}
    ieq = (tot["input_tokens"] * W_IN + tot["cache_creation_input_tokens"] * W_CW
           + tot["cache_read_input_tokens"] * W_CR + tot["output_tokens"] * W_OUT)
    start = ctx[0]
    reread = start * W_CR * (len(calls) - 1) / ieq if ieq else 0.0
    if kind == "sub":
        agent, mmodel = read_meta(path)
    else:
        agent, mmodel = "main", ""
    models = sorted({c[2] for c in calls if c[2] and not c[2].startswith("<")})
    model = ",".join(m.replace("claude-", "") for m in models) or mmodel or "-"
    sid = os.path.basename(path)[: -len(".jsonl")]
    if kind == "sub":
        sid = os.path.basename(os.path.dirname(os.path.dirname(path)))[:8] + "/" + sid.replace("agent-", "")[:8]
    else:
        sid = sid[:8]
    return {
        "first": calls[0][0], "id": sid, "kind": kind, "agent": agent, "model": model,
        "start": start, "last": ctx[-1], "max": max(ctx), "calls": len(calls),
        "ieq": ieq, "reread": reread,
        "cw": tot["cache_creation_input_tokens"], "cr": tot["cache_read_input_tokens"], "out": tot["output_tokens"],
    }


def k(n):
    return f"{n / 1000:.1f}k"


def pct(xs, p):
    xs = sorted(xs)
    if len(xs) == 1:
        return xs[0]
    q = statistics.quantiles(xs, n=4, method="inclusive")
    return {25: q[0], 50: statistics.median(xs), 75: q[2]}[p]


def main():
    ap = argparse.ArgumentParser(description="usage の数字だけを集計する台帳（本文は読まない）")
    ap.add_argument("--since", help="この時刻以降に始まった会話だけ（ISO。例 2026-11-29T10:00、TZ なしは手元の時刻）")
    ap.add_argument("--until", help="この時刻より前に始まった会話だけ")
    ap.add_argument("--kind", choices=("all", "main", "sub"), default="all", help="main=親の会話、sub=サブエージェント")
    ap.add_argument("--agent", help="サブエージェントの種類で絞る（crypto など。カンマ区切り可）")
    ap.add_argument("--summary", action="store_true", help="中央値 / p25 / p75 だけを出す")
    ap.add_argument("--tsv", action="store_true", help="TSV で出す")
    ap.add_argument("--dir", default=PROJ, help="会話の記録の場所")
    a = ap.parse_args()

    since = parse_time(a.since) if a.since else None
    until = parse_time(a.until) if a.until else None
    agents = set(a.agent.split(",")) if a.agent else None

    paths = []
    if a.kind in ("all", "main"):
        paths += [(p, "main") for p in glob.glob(os.path.join(a.dir, "*.jsonl"))]
    if a.kind in ("all", "sub"):
        paths += [(p, "sub") for p in glob.glob(os.path.join(a.dir, "*", "subagents", "agent-*.jsonl"))]

    rows = []
    for p, kind in paths:
        r = summarize(p, kind)
        if not r:
            continue
        try:
            t = parse_time(r["first"]) if r["first"] else None
        except ValueError:
            t = None
        if since and (t is None or t < since):
            continue
        if until and (t is None or t >= until):
            continue
        if agents and r["agent"] not in agents:
            continue
        r["t"] = t
        rows.append(r)
    rows.sort(key=lambda r: r["first"])

    if not rows:
        print("該当する会話なし", file=sys.stderr)
        return 1

    if a.summary:
        print(f"会話 {len(rows)} 本（{rows[0]['first'][:16]} 〜 {rows[-1]['first'][:16]} UTC）")
        print(f"{'項目':<8} {'p25':>9} {'中央値':>9} {'p75':>9}")
        for key, fmt in (("start", k), ("last", k), ("max", k), ("calls", str), ("ieq", k), ("reread", lambda x: f"{x * 100:.0f}%")):
            xs = [r[key] for r in rows]
            vals = [fmt(round(pct(xs, p)) if key == "calls" else pct(xs, p)) for p in (25, 50, 75)]
            print(f"{key:<8} {vals[0]:>9} {vals[1]:>9} {vals[2]:>9}")
        print(f"ieq 合計 {k(sum(r['ieq'] for r in rows))}")
        return 0

    cols = ("first", "id", "kind", "agent", "model", "start", "last", "max", "calls", "ieq", "reread")
    if a.tsv:
        print("\t".join(cols + ("cache_write", "cache_read", "output")))
        for r in rows:
            vals = [str(r[c]) if c not in ("ieq", "reread") else f"{r[c]:.3f}" if c == "reread" else f"{r[c]:.0f}" for c in cols]
            print("\t".join(vals + [str(r["cw"]), str(r["cr"]), str(r["out"])]))
        return 0

    print(f"{'開始(UTC)':<16} {'id':<17} {'agent':<12} {'model':<16} {'start':>7} {'last':>7} {'calls':>5} {'ieq':>8} {'reread':>6}")
    for r in rows:
        t = r["t"].strftime("%m-%d %H:%M") if r["t"] else "-"
        print(f"{t:<16} {r['id']:<17} {r['agent'][:12]:<12} {r['model'][:16]:<16} {k(r['start']):>7} {k(r['last']):>7} "
              f"{r['calls']:>5} {k(r['ieq']):>8} {r['reread'] * 100:>5.0f}%")
    print(f"計 {len(rows)} 本、ieq 合計 {k(sum(r['ieq'] for r in rows))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
