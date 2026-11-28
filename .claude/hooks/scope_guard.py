#!/usr/bin/env python3
"""PreToolUse hook: block network access to hosts not listed in scope.txt.

scope.txt: one host per line (e.g. chal.example.jp or 203.0.113.5). '#' starts a comment.
Hosts like localhost / 127.0.0.1 are always allowed.
"""
import json
import os
import re
import sys
from urllib.parse import urlsplit

ALWAYS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
NET_CMDS = re.compile(r"\b(curl|wget|nc|ncat|socat|ffuf|httpie|http|ssh|telnet|python3?\s+.*(requests|pwn|socket))\b")
HOST_RE = re.compile(
    r"(?:https?|wss?|ftp)://([A-Za-z0-9.\-\[\]:]+?)(?::\d+)?(?:/|\s|$|['\"])"
    r"|\b((?:\d{1,3}\.){3}\d{1,3})\b"
    r"|\b(?:nc|ncat|telnet)\s+(?:-\w+\s+)*([A-Za-z0-9.\-]+)\s+\d+"
)


def load_list(name):
    path = os.path.join(os.environ.get("CLAUDE_PROJECT_DIR", "."), name)
    try:
        with open(path, encoding="utf-8") as f:
            return {l.split("#")[0].strip().lower() for l in f if l.split("#")[0].strip()}
    except FileNotFoundError:
        return set()


def load_scope():
    return load_list("scope.txt")


def is_reference(host, refs):
    """reference.txt のホスト（先頭が「.」ならサブドメインも）か。WebFetch の閲覧だけに使う"""
    return any(host == r or (r.startswith(".") and (host.endswith(r) or host == r[1:])) for r in refs)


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
    if tool == "Bash" and re.search(r"python|ipython", text):
        # python -c / ヒアドキュメントに直接書いた remote('host', port) なども確認する
        extra |= set(CODE_HOST.findall(text))
    if tool == "Bash" and not NET_CMDS.search(text) and not extra:
        return 0
    hosts = {h.lower().strip("[]") for m in HOST_RE.findall(text) for h in m if h} | {h.lower() for h in extra}
    if tool == "WebFetch":
        # URL は正規の解析で接続先を決める（user@host や変わった書き方で正規表現をすり抜けないように）
        try:
            real = urlsplit(text.strip()).hostname
        except ValueError:
            real = None
        if not real:
            print(f"scope_guard: URL の接続先を判定できません: {text[:100]}", file=sys.stderr)
            return 2
        hosts = {real.lower()}
    scope = load_scope()
    refs = load_list("reference.txt") if tool == "WebFetch" else set()
    bad = sorted(h for h in hosts if h not in ALWAYS and h not in scope and not is_reference(h, refs))
    if bad:
        hint = "（参照サイトを読むだけなら reference.txt に追加。WebFetch のみ有効）" if tool == "WebFetch" else ""
        print(f"scope_guard: {', '.join(bad)} は scope.txt にありません。問題で指定された接続先なら人間が scope.txt に追加してください。{hint}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
