#!/usr/bin/env python3
"""ctfd-export.json（tools/ctfd-export.js の出力）から challenges/<genre>/<name>/ を作る。

usage: python3 tools/import-ctfd.py ~/ダウンロード/ctfd-export.json [--downloads ~/ダウンロード] [--add-scope]

- README.md（問題名・配点・カテゴリ・問題文・接続情報・ヒントの数とコスト）を書く。既存の README.md は上書きしない
- 配布ファイル ctfd-file__<id>__<name> を downloads から files/ へ移す
- 問題文と接続情報からホスト名・IP を拾い、scope.txt の候補として表示する（--add-scope で追記）
- 最後に docs/TRIAGE.md の下書き用に一覧を表示する
- CTFd で解いた問題（solved_ids / solved_by_me）を board.tsv に submitted ok として記録する（記録漏れを防ぐ）
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
GENRES = {"crypto": "crypto", "forensics": "forensics", "network": "network", "programming": "programming",
          "pwn": "pwn", "web": "web", "osint": "osint", "misc": "misc", "misc.": "misc", "welcome": "misc"}
HOST_RE = re.compile(
    r"(?:https?|wss?|ftp)://([A-Za-z0-9.\-]+)"          # URL のホスト
    r"|\b(?:nc|ncat|telnet|ssh)\s+(?:-\S+\s+)*(?:[\w.-]+@)?([A-Za-z0-9.\-]+)"  # nc host port / ssh user@host
    r"|\b((?:\d{1,3}\.){3}\d{1,3})\b")                 # 生の IPv4


def to_text(s):
    s = re.sub(r"<br\s*/?>|</p>|</div>|</li>", "\n", s or "", flags=re.I)
    s = re.sub(r"<li[^>]*>", "- ", s, flags=re.I)
    s = re.sub(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', r"\2 (\1)", s, flags=re.I | re.S)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\n{3,}", "\n\n", html.unescape(s)).strip()


def slug(c):
    ascii_part = re.sub(r"[^a-z0-9]+", "-", c["name"].lower()).strip("-")[:30]
    return f"c{c['id']}" + (f"-{ascii_part}" if ascii_part else "")


def sync_solved(data):
    """CTFd 上で解けている問題を board に submitted ok として記録する。人間が board.sh submitted を打ち忘れても、
    取り込み（差分）のたびに ★提出待ちが実態と揃う。"""
    solved = set(data.get("solved_ids") or []) | {c["id"] for c in data.get("challenges", []) if c.get("solved_by_me")}
    if not solved:
        return
    by_id = {}
    for g in sorted(os.listdir(os.path.join(ROOT, "challenges"))):
        gd = os.path.join(ROOT, "challenges", g)
        for n in sorted(os.listdir(gd)) if os.path.isdir(gd) else []:
            try:
                m = re.search(r"^- CTFd id: (\d+)", open(os.path.join(gd, n, "README.md"), encoding="utf-8").read(), re.M)
            except OSError:
                continue
            if m:
                by_id[int(m.group(1))] = f"{g}/{n}"
    board = os.path.join(ROOT, "board.tsv")
    status = {}
    if os.path.exists(board):
        for line in open(board, encoding="utf-8"):
            p = line.rstrip("\n").split("\t")
            if len(p) >= 2:
                status[p[0]] = p[1]
    marked = []
    for cid in sorted(solved):
        c = by_id.get(cid)
        if c and status.get(c) != "submitted":
            subprocess.run(["bash", os.path.join(ROOT, "tools", "board.sh"), "submitted", c, "ok"],
                           check=False, stdout=subprocess.DEVNULL)
            marked.append(c)
    print(f"\n== CTFd で解答済み: {len(solved)} 問（board に submitted ok を記録: {len(marked)} 問）==")
    for c in marked:
        print(f"  {c}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("export")
    ap.add_argument("--downloads", default=os.path.expanduser("~/ダウンロード"))
    ap.add_argument("--add-scope", action="store_true")
    a = ap.parse_args()
    data = json.load(open(a.export, encoding="utf-8"))
    ctfd_host = re.sub(r"^https?://", "", data.get("origin", "")).split("/")[0].lower()

    rows, hosts = [], {}
    for c in sorted(data["challenges"], key=lambda c: (c["category"].lower(), c["value"], c["id"])):
        genre = GENRES.get(c["category"].strip().lower(), "misc")
        name = slug(c)
        d = os.path.join(ROOT, "challenges", genre, name)
        os.makedirs(os.path.join(d, "files"), exist_ok=True)
        os.makedirs(os.path.join(d, "work"), exist_ok=True)
        open(os.path.join(d, "notes.md"), "a").close()
        desc, conn = to_text(c["description"]), to_text(c.get("connection_info", ""))
        readme = os.path.join(d, "README.md")
        if not os.path.exists(readme):
            hints = ", ".join(f"#{i+1}: {h['cost']}点" for i, h in enumerate(c.get("hints", []))) or "なし"
            with open(readme, "w", encoding="utf-8") as f:
                f.write(f"# {c['name']} ({c['category']})\n\n"
                        f"- CTFd id: {c['id']}\n- 配点: {c['value']}\n- フラグ形式: FLAG{{...}}（問題文の指定を優先）\n"
                        f"- ヒント: {hints}（15:00 までは使わない。開くのは人間）\n"
                        f"- 正解者数（取込時）: {c.get('solves')}\n- 配布ファイル: {', '.join(x['name'] for x in c['files']) or 'なし'}\n")
                if conn:
                    f.write(f"- 接続情報: {conn}\n")
                f.write(f"\n## 問題文\n\n{desc}\n")
        moved = []
        for x in c["files"]:
            src = os.path.join(a.downloads, x.get("local", "\0"))
            dst = os.path.join(d, "files", x["name"])
            if os.path.exists(src):
                shutil.move(src, dst)
                os.chmod(dst, 0o444)
                moved.append(x["name"])
            elif not os.path.exists(dst):
                moved.append(f"{x['name']}(未取得)")
        for m in HOST_RE.finditer(desc + "\n" + conn):
            h = next(g for g in m.groups() if g).lower().rstrip(".")
            if h and h != ctfd_host and "." in h:
                hosts.setdefault(h, set()).add(f"{genre}/{name}")
        rows.append((genre, name, c["value"], len(c.get("hints", [])), c["name"], moved))

    print(f"== 取り込み: {len(rows)} 問 ==")
    for g, n, v, nh, title, moved in rows:
        print(f"  {g}/{n:28s} {v:>3}点 ヒント{nh} | {title} | {', '.join(moved) or '-'}")
    scope = os.path.join(ROOT, "scope.txt")
    have = {l.split("#")[0].strip().lower() for l in open(scope, encoding="utf-8")} if os.path.exists(scope) else set()
    new = {h: s for h, s in hosts.items() if h not in have}
    print(f"\n== scope.txt 候補（問題文に書かれた接続先）: {len(new)} 件 ==")
    for h, s in sorted(new.items()):
        print(f"  {h}    # {', '.join(sorted(s))}")
    if new and a.add_scope:
        with open(scope, "a", encoding="utf-8") as f:
            for h, s in sorted(new.items()):
                f.write(f"{h}  # {', '.join(sorted(s))}\n")
        print("  → scope.txt に追記しました")
    elif new:
        print("  → 追記するには --add-scope を付けて再実行")
    sync_solved(data)
    left = [f for f in os.listdir(a.downloads) if f.startswith("ctfd-file__")] if os.path.isdir(a.downloads) else []
    if left:
        print(f"\n!! downloads に未処理の配布ファイルが {len(left)} 件あります: {left[:5]}")


if __name__ == "__main__":
    sys.exit(main())
