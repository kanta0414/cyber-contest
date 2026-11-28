#!/usr/bin/env python3
"""PreToolUse hook: block network access to hosts not listed in scope.txt.

scope.txt: one host per line (e.g. chal.example.jp or 203.0.113.5). '#' starts a comment.
Hosts like localhost / 127.0.0.1 are always allowed.
"""
import json
import os
import re
import sys

ALWAYS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
NET_CMDS = re.compile(r"\b(curl|wget|nc|ncat|socat|ffuf|httpie|http|ssh|telnet|python3?\s+.*(requests|pwn|socket))\b")
HOST_RE = re.compile(
    r"(?:https?|wss?|ftp)://([A-Za-z0-9.\-\[\]:]+?)(?::\d+)?(?:/|\s|$|['\"])"
    r"|\b((?:\d{1,3}\.){3}\d{1,3})\b"
    r"|\b(?:nc|ncat|telnet)\s+(?:-\w+\s+)*([A-Za-z0-9.\-]+)\s+\d+"
)


def load_scope():
    path = os.path.join(os.environ.get("CLAUDE_PROJECT_DIR", "."), "scope.txt")
    try:
        with open(path, encoding="utf-8") as f:
            return {l.split("#")[0].strip().lower() for l in f if l.split("#")[0].strip()}
    except FileNotFoundError:
        return set()


PY_RUN = re.compile(r"(?:^|[\s;&|(])(?:\S*/)?python3?(?:\.\d+)?\s+(?:-\w+\s+)*([^\s;&|]+\.py)\b")
CODE_HOST = re.compile(r"""(?:remote|connect|create_connection)\(\s*\(?\s*['"]([A-Za-z0-9.\-]+)['"]""")


def script_hosts(cmd, cwd):
    """python で .py を実行するコマンドなら、スクリプト内に書かれた接続先も確認する（コメント行は除く）"""
    found = set()
    for path in PY_RUN.findall(cmd):
        full = os.path.join(cwd or ".", os.path.expanduser(path))
        try:
            with open(full, encoding="utf-8", errors="ignore") as f:
                body = "\n".join(l for l in f if not l.lstrip().startswith("#"))
        except OSError:
            continue
        found |= {h for m in HOST_RE.findall(body) for h in m if h}
        found |= set(CODE_HOST.findall(body))
    return found


def main():
    data = json.load(sys.stdin)
    tool = data.get("tool_name")
    inp = data.get("tool_input", {})
    text = inp.get("url", "") if tool == "WebFetch" else inp.get("command", "")
    extra = script_hosts(text, data.get("cwd")) if tool == "Bash" else set()
    if tool == "Bash" and not NET_CMDS.search(text) and not extra:
        return 0
    hosts = {h.lower().strip("[]") for m in HOST_RE.findall(text) for h in m if h} | {h.lower() for h in extra}
    bad = sorted(h for h in hosts if h not in ALWAYS and h not in load_scope())
    if bad:
        print(f"scope_guard: {', '.join(bad)} は scope.txt にありません。問題で指定された接続先なら人間が scope.txt に追加してください。", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
