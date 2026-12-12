#!/usr/bin/env python3
"""問題フォルダの初手偵察を一括で行い、FLAG 候補と手がかりを表示する（配布ファイルは実行しない）。

usage: ~/ctf/.venv/bin/python -I tools/recon.py challenges/<genre>/<name> [...]
       ~/ctf/.venv/bin/python -I tools/recon.py --all          challenges/*/* を全部
結果は各問題の work/recon.txt にも保存する。アーカイブは work/extract/ に展開して中身も調べる。

公式例題での実績: Web(コメント逆順) / Network(DNS 16進) / Pwn(exe 内の平文) / Forensics(jpg 偽装 zip の隠しファイル) /
Misc(画像 LSB) はこの初手だけでフラグが出る。
"""
import argparse
import base64
import binascii
import glob
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PY = os.path.expanduser("~/ctf/.venv/bin/python")
FLAG_RE = re.compile(rb"(?i)flag\{[^}\n]{1,200}\}")
REV_RE = re.compile(rb"(?i)\}[^{\n]{1,200}\{galf")
TOKEN_RE = re.compile(rb"[A-Za-z0-9+/=_\-]{16,}")
IMG = (".png", ".bmp", ".gif", ".tif", ".tiff", ".webp", ".jpg", ".jpeg")
ARCH_MAGIC = {b"PK\x03\x04": "zip", b"7z\xbc\xaf": "7z", b"Rar!": "rar", b"\x1f\x8b": "gzip", b"BZh": "bzip2"}


def run(cmd, timeout=60, cwd=None):
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, cwd=cwd)
        return (p.stdout + p.stderr).decode(errors="replace")
    except FileNotFoundError:
        return f"(コマンドなし: {cmd[0]})"
    except subprocess.TimeoutExpired:
        return f"(タイムアウト {timeout}s: {' '.join(cmd[:3])})"


class Report:
    def __init__(self):
        self.lines, self.flags, self.lsb, self.work = [], [], [], None

    def h(self, t):
        self.lines.append(f"\n## {t}")

    def add(self, t, limit=40):
        ls = [l for l in t.rstrip().splitlines() if l.strip()]
        self.lines += ls[:limit] + ([f"... ({len(ls) - limit} 行省略)"] if len(ls) > limit else [])

    def flag(self, where, s):
        if re.search(r"[^\x20-\x7e]", s):  # FLAG{結果} のような問題文の形式例は除外
            return
        if re.fullmatch(r"(?i)flag\{(%[-\d.]*[sdixXu]|x+|\.+|…|\*+|\{\}|flag)\}", s):  # printf 書式・形式例（flag{%d} / FLAG{XXXX}）
            return
        if s not in (x for _, x in self.flags):
            self.flags.append((where, s))


def _enc_cores():
    """flag{ / FLAG{ / Flag{ を base64・base32・hex にした時に必ず現れる部分文字列（位置ずれ 3 通り込み）"""
    cores = []
    for p in (b"flag{", b"FLAG{", b"Flag{"):
        for k in range(3):
            e = base64.b64encode(b"\0" * k + p)
            cores.append(("b64", e[(4 * k + 2) // 3: -2]))
        cores.append(("b32", base64.b32encode(p)[:7]))
        cores.append(("hex", p.hex().encode()))
        cores.append(("hex", p.hex().upper().encode()))
    return cores


ENC_CORES = _enc_cores()
B64_TOK = re.compile(rb"[A-Za-z0-9+/=_\-]{8,}")


def scan_encoded(rep, where, data):
    """ファイル全体から base64/base32/hex でエンコードされたフラグを探す（例: SQLite の削除済みレコード内の ZmxhZ...）"""
    for kind, core in ENC_CORES:
        start = 0
        while True:
            i = data.find(core, start)
            if i < 0:
                break
            start = i + 1
            m = next((m for m in B64_TOK.finditer(data, max(0, i - 8), i + 400) if m.start() <= i < m.end()), None)
            if not m:
                continue
            tok = m.group()
            for cut in range(4):
                t = tok[cut:]
                try:
                    if kind == "b64":
                        dec = base64.b64decode(t.replace(b"-", b"+").replace(b"_", b"/") + b"=" * (-len(t) % 4))
                    elif kind == "b32":
                        dec = base64.b32decode(t.rstrip(b"=") + b"=" * (-len(t.rstrip(b"=")) % 8))
                    else:
                        dec = binascii.unhexlify(t[: len(t) // 2 * 2])
                except Exception:
                    continue
                for f in FLAG_RE.finditer(dec):
                    rep.flag(f"{where} ({kind} エンコード)", f.group().decode(errors="replace"))


def scan_bytes(rep, where, data):
    scan_encoded(rep, where, data)
    for m in FLAG_RE.finditer(data):
        rep.flag(where, m.group().decode(errors="replace"))
    for m in REV_RE.finditer(data):
        rep.flag(where + " (逆順)", m.group()[::-1].decode(errors="replace"))
    u16 = data.replace(b"\x00", b"") if data.count(b"\x00") > len(data) // 4 else b""
    for m in FLAG_RE.finditer(u16):
        rep.flag(where + " (UTF-16)", m.group().decode(errors="replace"))


def autodecode(rep, where, text):
    seen = 0
    for tok in sorted(set(TOKEN_RE.findall(text)), key=len, reverse=True)[:15]:
        out = run([sys.executable, "-I", os.path.join(ROOT, "tools/autodecode.py"), "-s", tok.decode()], timeout=20)
        if out.startswith(("FLAG{", "flag{", "Flag{")) or re.match(r"(?i)flag\{", out):
            m = re.search(r"(?i)flag\{[^}\n]*\}", out)
            route = out.split("<-", 1)[1].strip() if "<-" in out else ""
            if m:
                rep.flag(f"{where} (autodecode {route})", m.group())
            seen += 1
    return seen


def dns_tunnel(rep, where, dns_names):
    """DNS トンネリング: 可変ラベルを1つ持つクエリをテンプレートごとにまとめ、出現順に連結してデコードを試す"""
    groups = {}
    for name in dns_names.split():
        labels = name.rstrip(".").split(".")
        var = [i for i, l in enumerate(labels) if re.fullmatch(r"[A-Za-z0-9+/=_\-]{8,63}", l) and re.search(r"\d", l)]
        if len(var) != 1:
            continue
        key = ".".join("*" if i == var[0] else l for i, l in enumerate(labels))
        groups.setdefault(key, []).append(labels[var[0]])
    for key, parts in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        if len(parts) < 5:
            continue
        joined = "".join(parts)
        cands = []
        for name, f in (("b32", lambda x: base64.b32decode(x.upper() + "=" * (-len(x) % 8))),
                        ("b64", lambda x: base64.b64decode(x + "=" * (-len(x) % 4), altchars=b"-_")),
                        ("hex", lambda x: binascii.unhexlify(x[: len(x) // 2 * 2]))):
            try:
                cands.append((name, f(joined)))
            except Exception:
                pass
        for name, dec in cands:
            printable = sum(32 <= c < 127 for c in dec) / max(len(dec), 1)
            if printable > 0.7:
                rep.add(f"!! DNS トンネル候補 {key}（{len(parts)} 件, {name}）: {dec[:200]!r}")
                (open(os.path.join(rep.work, f"dns-tunnel-{name}.bin"), "wb").write(dec) if rep.work else None)
            scan_bytes(rep, f"{where} DNS トンネル {key}", dec)


def magic_kind(path):
    with open(path, "rb") as f:
        head = f.read(8)
    for m, k in ARCH_MAGIC.items():
        if head.startswith(m):
            return k
    return None


def recon_file(rep, path, work, depth=0):
    rel = os.path.relpath(path, work if depth else os.path.dirname(path))
    rep.h(f"{rel}  ({os.path.getsize(path)} bytes)")
    ftype = run(["file", "-b", path]).strip()
    rep.add(f"file: {ftype}")
    ext = os.path.splitext(path)[1].lower()
    kind = magic_kind(path)
    if kind and ext not in (f".{kind}", ".zip", ".jar", ".docx", ".xlsx", ".pptx", ".apk", ".gz", ".tgz", ".7z", ".rar", ".bz2"):
        rep.add(f"!! 拡張子 {ext or '(なし)'} だが中身は {kind}（偽装）")
    data = open(path, "rb").read(50_000_000)
    scan_bytes(rep, rel, data)
    if len(data) < 200_000 and data.count(b"\x00") < 5:
        autodecode(rep, rel, data)

    if kind in ("zip", "7z", "rar", "gzip", "bzip2") and depth < 2:
        listing = run(["7z", "l", "-slt", path], timeout=60)
        attrs = re.findall(r"Path = (.+)\n(?:.*\n)*?Attributes = (\S*)", listing)
        enc = "Encrypted = +" in listing
        rep.add("アーカイブ内: " + ", ".join(f"{p}[{a}]" for p, a in attrs[1:20]))
        if any("H" in a for _, a in attrs):
            rep.add("!! 隠し属性(H)のファイルあり")
        if enc:
            rep.add("!! 暗号化アーカイブ → zip2john + john（rockyou）/ 問題文から推測できるパスワードを先に試す")
        else:
            dst = os.path.join(work, "extract", os.path.basename(path))
            os.makedirs(dst, exist_ok=True)
            run(["7z", "x", "-y", f"-o{dst}", path], timeout=120)
            for sub in sorted(glob.glob(os.path.join(dst, "**", "*"), recursive=True)):
                if os.path.isfile(sub):
                    recon_file(rep, sub, work, depth + 1)

    if ext in IMG or "image" in ftype:
        ex = run(["exiftool", "-s", "-G1", "-Comment", "-UserComment", "-ImageDescription", "-Artist", "-Copyright",
                  "-XPComment", "-Title", "-Subject", "-Keywords", "-Description", "-Make", "-Model",
                  "-DateTimeOriginal", "-GPSPosition", "-Software", path])
        rep.add(ex)
        scan_bytes(rep, rel + " exif", ex.encode())
        if "GPS" in ex:
            rep.add("!! GPS あり → OSINT の手がかり（地図で確認）")
        if ext in (".png", ".bmp", ".gif", ".tif", ".tiff", ".webp") or "PNG" in ftype:
            out = run([PY, "-I", os.path.join(ROOT, "tools/lsb.py"), path], timeout=120)
            rep.add("lsb.py:\n" + out.replace(os.path.dirname(path) + "/", ""), limit=10)
            first = re.search(r"\[xy,rgb,bit0,msbfirst\] (.*)", out)
            if first:
                rep.lsb.append((os.path.basename(path), first.group(1)))
            scan_bytes(rep, rel + " LSB", out.encode())
            rep.add(run(["pngcheck", path]) if "PNG" in ftype else "")
        if "JPEG" in ftype:
            out = run(["steghide", "info", "-p", "", path], timeout=20)
            rep.add("steghide(空パスワード): " + out.splitlines()[0] if out else "")
        bw = run(["binwalk", "-q", path], timeout=120) if shutil.which("binwalk") else ""
        rep.add("binwalk:\n" + bw, limit=12)

    if ext in (".pcap", ".pcapng", ".cap") or "capture" in ftype:
        rep.add("プロトコル階層:\n" + run(["tshark", "-r", path, "-qz", "io,phs"], timeout=120), limit=30)
        dns = run(["tshark", "-r", path, "-Y", "dns.flags.response==0", "-T", "fields", "-e", "dns.qry.name"], timeout=120)
        names = sorted(set(dns.split()), key=len, reverse=True)
        rep.add("DNS クエリ（長い順）: " + ", ".join(names[:15]))
        for n in names[:30]:
            lab = n.split(".")[0]
            if re.fullmatch(r"[0-9a-fA-F]{8,}", lab):
                rep.add(f"!! 16進のサブドメイン: {lab} → {bytes.fromhex(lab[:len(lab)//2*2]).decode(errors='replace')}")
                scan_bytes(rep, rel + " DNS", bytes.fromhex(lab[:len(lab)//2*2]))
        dns_tunnel(rep, rel, dns)
        http = run(["tshark", "-r", path, "-Y", "http.request", "-T", "fields", "-e", "http.host", "-e", "http.request.uri"], timeout=120)
        rep.add("HTTP リクエスト:\n" + http, limit=15)
        creds = run(["tshark", "-r", path, "-qz", "credentials"], timeout=120)
        rep.add("認証情報:\n" + creds, limit=10)
        for proto in ("http", "smb", "tftp", "imf", "ftp-data"):
            objdir = os.path.join(work, f"{proto}-objects")
            run(["tshark", "-r", path, "--export-objects", f"{proto},{objdir}"], timeout=120)
            if os.path.isdir(objdir) and os.listdir(objdir):
                rep.add(f"{proto} オブジェクトを {objdir} に保存: {', '.join(os.listdir(objdir)[:10])}")
                for o in os.listdir(objdir)[:50]:
                    scan_bytes(rep, f"{rel} {proto}:{o}", open(os.path.join(objdir, o), "rb").read(20_000_000))
        streams = run(["tshark", "-r", path, "-qz", "conv,tcp"], timeout=120)
        rep.add("TCP 会話:\n" + streams, limit=12)
        raw = run(["tshark", "-r", path, "-T", "fields", "-e", "tcp.payload", "-e", "udp.payload"], timeout=120)
        blob = b"".join(binascii.unhexlify(x) for x in re.findall(r"[0-9a-f]{2,}", raw) if len(x) % 2 == 0)
        scan_bytes(rep, rel + " payload", blob)

    if "PE32" in ftype or "ELF" in ftype or ext in (".exe", ".dll", ".elf", ".so"):
        s = run(["strings", "-n", "6", path]) + run(["strings", "-n", "6", "-el", path])
        hits = [l for l in s.splitlines() if re.search(r"(?i)flag|pass|key|secret|correct|wrong|enter|input|thief|treasure", l)]
        rep.add("気になる文字列:\n" + "\n".join(hits[:25]))
        if "ELF" in ftype:
            rep.add(run(["checksec", "--file=" + path]), limit=12)
        if ".NET" in ftype or "Mono" in ftype:
            dst = os.path.join(work, "ilspy-" + os.path.basename(path))
            rep.add("!! .NET → ilspycmd で逆コンパイル: " + dst)
            run(["ilspycmd", "-p", "-o", dst, path], timeout=180)
            for src in glob.glob(os.path.join(dst, "**", "*.cs"), recursive=True)[:200]:
                scan_bytes(rep, rel + " (C#)", open(src, "rb").read())
        if re.search(r"(?i)pyinstaller|_MEIPASS|PYZ-00|python3\d*\.dll", s):
            rep.add("!! PyInstaller → pyinstxtractor-ng で展開し、中の .pyc を pycdc（版は展開ログの Python バージョン）")
            run(["pyinstxtractor-ng", path], timeout=180, cwd=work)
        if "PE32" in ftype or "ELF" in ftype:
            rep.add("→ 中身を読むなら: bash tools/ghidra-decompile.sh <このファイル>（約1〜2分、同時に1本）")

    if ext in (".eml", ".msg", ".mbox") or "RFC 822" in ftype or "mail" in ftype.lower():
        out = run([sys.executable, "-I", os.path.join(ROOT, "tools/mailhops.py"), path], timeout=60)
        rep.add("mailhops.py（Received は下から数える）:\n" + out, limit=40)
        scan_bytes(rep, rel + " mail", out.encode())

    if "SQLite" in ftype:
        import sqlite3
        try:
            con = sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)
            tabs = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
            rep.add("テーブル: " + ", ".join(f"{t}({con.execute(f'select count(*) from \"{t}\"').fetchone()[0]})" for t in tabs))
            for t in tabs:
                for row in con.execute(f'select * from "{t}"'):
                    scan_bytes(rep, f"{rel} {t}", repr(row).encode())
            free = con.execute("pragma freelist_count").fetchone()[0]
            if free:
                rep.add(f"!! freelist ページ {free} → 削除済みレコードが残っている可能性（strings / エンコード検索はファイル全体に実施済み）")
            seq = dict(con.execute("select name, seq from sqlite_sequence")) if "sqlite_sequence" in tabs else {}
            for t, sq in seq.items():
                n = con.execute(f'select count(*) from "{t}"').fetchone()[0]
                if sq and sq > n:
                    rep.add(f"!! {t}: AUTOINCREMENT 最大 {sq} に対し現存 {n} 行 → 削除された行あり")
        except Exception as e:
            rep.add(f"sqlite 読み取り失敗: {e}")

    if ext == ".pyc":
        rep.add(f"pyc magic: {data[:4].hex()} → pycdc / 同じ版の Python で marshal")
        rep.add(run(["pycdc", path], timeout=30), limit=30)
    if ext in (".c", ".cpp", ".rs", ".go", ".java"):
        rep.add("!! ソースあり → 写しを work/ で修正・コンパイルして挙動を確認（配布バイナリそのものは実行しない）")
    if ext in (".py", ".txt", ".csv", ".json", ".html", ".js", ".md", ".c", ".sage"):
        rep.add("先頭:\n" + data[:1500].decode(errors="replace"), limit=30)
    if "PDF" in ftype or ext in (".docx", ".xlsx", ".pptx", ".doc", ".xls"):
        rep.add(run(["exiftool", "-s", path]), limit=20)


def recon(chal):
    chal = os.path.abspath(chal)
    work = os.path.join(chal, "work")
    os.makedirs(work, exist_ok=True)
    rep = Report()
    rep.work = work
    readme = os.path.join(chal, "README.md")
    if os.path.exists(readme):
        t = open(readme, "rb").read()
        scan_bytes(rep, "README", t)
        autodecode(rep, "README", t.split(b"## \xe5\x95\x8f\xe9\xa1\x8c\xe6\x96\x87")[-1])  # 「## 問題文」以降
        body = t.split(b"## \xe5\x95\x8f\xe9\xa1\x8c\xe6\x96\x87")[-1]
        for m in re.finditer(rb"(?:[A-Z]{3,}[ \n]*){8,}", body):  # 大文字だけの長い暗号文（5文字区切りなど）→ 古典暗号
            ct = re.sub(rb"[^A-Z]", b"", m.group()).decode()
            if len(ct) >= 40:
                out = run([sys.executable, "-I", os.path.join(ROOT, "tools/classic.py"), ct], timeout=120)
                rep.h(f"classic.py（大文字の暗号文 {len(ct)} 文字）")
                rep.add(out, limit=12)
                scan_bytes(rep, "README (古典暗号)", out.encode())
        for m in re.finditer(rb"\b([A-Za-z]{4})\{[^}\n]{3,200}\}", t):  # FLAG{ と同じ形の暗号文 → 古典暗号
            if m.group(1).upper() != b"FLAG":
                out = run([sys.executable, "-I", os.path.join(ROOT, "tools/classic.py"), m.group().decode()], timeout=60)
                rep.h("classic.py: " + m.group().decode())
                rep.add(out, limit=6)
                top = re.search(r"★\s+(\d+)%\s+(.+?)\s+(FLAG\{[^}]*\})", out)
                if top and int(top.group(1)) >= 50:
                    rep.flag(f"README (古典暗号 {top.group(2).strip()})", top.group(3))
    files = sorted(p for p in glob.glob(os.path.join(chal, "files", "**", "*"), recursive=True) if os.path.isfile(p))
    if not files:
        rep.h("配布ファイルなし（Web / 接続型 / 問題文だけの問題）")
    for p in files:
        recon_file(rep, p, work)
    if len(rep.lsb) > 1:  # 複数画像にフラグを分割して埋め込むパターン（公式例題 Misc）
        joined = "".join(t for _, t in sorted(rep.lsb))
        rep.h("LSB 先頭の連結（ファイル名順）: " + joined[:300])
        scan_bytes(rep, "LSB 連結", joined.encode())
    head = [f"# recon: {os.path.relpath(chal, ROOT)}", "## FLAG 候補（必ず再現・形式確認してから提出）"]
    head += [f"- {s}   ← {w}" for w, s in rep.flags] or ["- なし"]
    text = "\n".join(head + rep.lines) + "\n"
    open(os.path.join(work, "recon.txt"), "w", encoding="utf-8").write(text)
    return rep.flags, text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chals", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("-q", "--quiet", action="store_true", help="FLAG 候補だけ表示")
    ap.add_argument("-j", "--jobs", type=int, default=4, help="同時に調べる問題数（既定 4。大きい pcap などで全体が待たされないように）")
    a = ap.parse_args()
    chals = sorted(glob.glob(os.path.join(ROOT, "challenges", "*", "*"))) if a.all else a.chals
    chals = [c for c in chals if os.path.isdir(c)]
    # 中身は外部コマンド待ちが大半なのでスレッドで並列にする。表示は問題順のまま
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        results = list(ex.map(recon, chals))
    for c, (flags, text) in zip(chals, results):
        if a.quiet:
            print(f"{os.path.relpath(os.path.abspath(c), ROOT)}: " + (", ".join(s for _, s in flags) or "-"))
        else:
            print(text)


if __name__ == "__main__":
    main()
