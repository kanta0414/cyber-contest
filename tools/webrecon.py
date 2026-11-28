#!/usr/bin/env python3
"""Web 問題の初手偵察（GET のみ・少数リクエスト・scope.txt のホストだけ）。

usage: ~/ctf/.venv/bin/python -I tools/webrecon.py <URL> [--chal challenges/web/<name>] [--no-paths]
  - トップページのヘッダ・Cookie（JWT / Flask session / base64 を自動デコード）・HTML コメント・
    hidden input・フォーム・リンクされた JS/CSS（同一オリジン最大10件）を調べる
  - よくあるパス（robots.txt, .git/HEAD など十数件）を1回ずつ GET する（総当たりはしない）
  - FLAG{...}（逆順・base64・hex・rot13 も）を全レスポンスから探す
  - --chal を付けると結果を <chal>/work/webrecon.txt に保存する
POST・パラメータ改ざん・SQLi は行わない（それは人間/Claude が結果を見て、少数回で手作業する）。
"""
import argparse
import base64
import codecs
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ALWAYS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
PATHS = ["/robots.txt", "/sitemap.xml", "/.git/HEAD", "/.env", "/flag", "/flag.txt", "/admin", "/login",
         "/api", "/backup.zip", "/index.php.bak", "/.DS_Store", "/static/", "/source", "/debug"]
FLAG_RE = re.compile(r"(?i)flag\{[^}\n]{1,200}\}")
REV_RE = re.compile(r"(?i)\}[^{\n]{1,200}\{galf")
ENC_HINTS = {"ZmxhZ3": "base64(flag{)", "RkxBR3": "base64(FLAG{)", "666c61677b": "hex(flag{)",
             "464c41477b": "hex(FLAG{)", "synt{": "rot13(flag{)", "SYNT{": "rot13(FLAG{)"}
INTERESTING = re.compile(r"(?i)\b(admin|debug|password|passwd|secret|todo|fixme|token|api[_-]?key|internal|role|is_?admin)\b")
DELAY = 0.2
MAX_REQ = 40


class Rep:
    def __init__(self):
        self.lines = []

    def add(self, s=""):
        print(s)
        self.lines.append(s)


def load_scope():
    try:
        with open(os.path.join(ROOT, "scope.txt"), encoding="utf-8") as f:
            return {l.split("#")[0].strip().lower() for l in f if l.split("#")[0].strip()}
    except FileNotFoundError:
        return set()


class Client:
    def __init__(self, rep):
        self.rep, self.n = rep, 0
        self.opener = urllib.request.build_opener(urllib.request.HTTPRedirectHandler())

    def get(self, url):
        if self.n >= MAX_REQ:
            return None
        self.n += 1
        time.sleep(DELAY)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ctf-webrecon)"})
        try:
            r = self.opener.open(req, timeout=10)
            return r.status, r.headers, r.read(2_000_000), r.geturl()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read(200_000), url
        except Exception as e:  # noqa: BLE001
            self.rep.add(f"  [ERR] {url}: {e}")
            return None


def b64pad(s):
    return s + "=" * (-len(s) % 4)


def try_decode_cookie(rep, name, val):
    v = urllib.parse.unquote(val)
    parts = v.split(".")
    if len(parts) == 3 and v.startswith("eyJ"):
        try:
            hdr = json.loads(base64.urlsafe_b64decode(b64pad(parts[0])))
            body = json.loads(base64.urlsafe_b64decode(b64pad(parts[1])))
            rep.add(f"  !! JWT {name}: header={hdr} payload={body}")
            if str(hdr.get("alg", "")).lower() in ("none", "hs256"):
                rep.add("     → alg=none 改ざん / 弱い HS256 鍵（rockyou 少数語）を検討")
            return
        except Exception:  # noqa: BLE001
            pass
    if v.startswith(".") and len(parts) >= 3:  # Flask session（zlib 圧縮）
        try:
            rep.add(f"  !! Flask session {name}: {zlib.decompress(base64.urlsafe_b64decode(b64pad(parts[1])))[:300]!r}")
            rep.add("     → SECRET_KEY が分かれば flask-unsign で改ざん")
            return
        except Exception:  # noqa: BLE001
            pass
    if len(parts) >= 2 and parts[0].startswith("eyJ"):
        try:
            rep.add(f"  !! Flask session {name}: {base64.urlsafe_b64decode(b64pad(parts[0]))[:300]!r}")
            return
        except Exception:  # noqa: BLE001
            pass
    for dec in (lambda s: base64.b64decode(b64pad(s), validate=True), lambda s: bytes.fromhex(s)):
        try:
            d = dec(v)
            if d and all(32 <= c < 127 for c in d):
                rep.add(f"  !! Cookie {name} をデコード: {d[:300]!r}")
                return
        except Exception:  # noqa: BLE001
            pass
    if re.search(r"(?i)(admin|role|user|auth|login|guest|false|true|0|1)$", v) or INTERESTING.search(name):
        rep.add(f"  !! Cookie {name}={v[:100]} → 値の書き換え（admin/true/1）を検討")


def scan_text(rep, where, text, hits):
    for m in FLAG_RE.findall(text):
        if m not in hits:
            hits.add(m)
            rep.add(f"  ★ FLAG 候補 [{where}]: {m}")
    for m in REV_RE.findall(text):
        if m[::-1] not in hits:
            hits.add(m[::-1])
            rep.add(f"  ★ 逆順の FLAG 候補 [{where}]: {m[::-1]}")
    for k, desc in ENC_HINTS.items():
        i = text.find(k)
        if i >= 0:
            frag = text[i:i + 120].split()[0] if text[i:i + 120].split() else text[i:i + 120]
            rep.add(f"  ★ エンコードされた FLAG の疑い [{where}] {desc}: {frag[:120]}")
            d = ""
            try:
                if desc.startswith("base64"):
                    d = base64.b64decode(b64pad(re.match(r"[A-Za-z0-9+/]+", frag).group(0))).decode("utf-8", "replace")
                elif desc.startswith("hex"):
                    hx = re.match(r"[0-9a-fA-F]+", frag).group(0)
                    d = bytes.fromhex(hx[:len(hx) // 2 * 2]).decode("utf-8", "replace")
                elif desc.startswith("rot13"):
                    d = codecs.decode(frag, "rot13")
            except Exception:  # noqa: BLE001
                pass
            if d:
                rep.add(f"     → {d[:200]}")
                hits.update(FLAG_RE.findall(d))


def analyze_html(rep, base, body, hits):
    text = body.decode("utf-8", "replace")
    scan_text(rep, base, text, hits)
    for c in re.findall(r"<!--(.*?)-->", text, re.S):
        c = c.strip()
        if c:
            rep.add(f"  !! HTML コメント: {c[:300]}")
            if c[::-1] != c and re.search(r"\}.*\{", c):
                rep.add(f"     逆順: {c[::-1][:300]}")
    for m in re.finditer(r"<input[^>]*type=['\"]?hidden[^>]*>", text, re.I):
        rep.add(f"  !! hidden input: {m.group(0)[:200]}")
    for m in re.finditer(r"<form[^>]*>", text, re.I):
        rep.add(f"  フォーム: {m.group(0)[:200]}")
        names = re.findall(r"name=['\"]?([\w\-\[\]]+)", text[m.end():m.end() + 3000].split("</form>")[0])
        if names:
            rep.add(f"     フィールド: {', '.join(names)}")
    for m in re.finditer(r"/\*(.*?)\*/|(?<![:'\"])//\s*(\S.*)", text):
        c = (m.group(1) or m.group(2) or "").strip()
        if c and INTERESTING.search(c):
            rep.add(f"  !! JS/CSS コメント: {c[:200]}")
    meta = re.findall(r"<meta[^>]+>", text, re.I)
    for m in meta:
        if re.search(r"(?i)generator|author|description", m):
            rep.add(f"  meta: {m[:200]}")
    links = set()
    for m in re.finditer(r"(?:src|href)=['\"]([^'\"#]+)['\"]", text, re.I):
        links.add(html.unescape(m.group(1)))
    return text, links


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--chal")
    ap.add_argument("--no-paths", action="store_true")
    a = ap.parse_args()
    url = a.url if "://" in a.url else "http://" + a.url
    u = urllib.parse.urlsplit(url)
    host = (u.hostname or "").lower()
    if host not in ALWAYS and host not in load_scope():
        sys.exit(f"NG: {host} は scope.txt にありません（問題文の接続先なら人間が追記）")
    origin = f"{u.scheme}://{u.netloc}"
    rep, cl, hits = Rep(), None, set()
    cl = Client(rep)
    rep.add(f"== webrecon {url} ==")
    r = cl.get(url)
    if not r:
        sys.exit("トップページに接続できません（VPN・URL・ポートを確認）")
    st, hd, body, final = r
    rep.add(f"[GET] {url} → {st} {len(body)}B" + (f"（リダイレクト先 {final}）" if final != url else ""))
    rep.add("== ヘッダ ==")
    for k, v in hd.items():
        if k.lower() in ("server", "x-powered-by", "set-cookie", "location", "www-authenticate", "content-type") \
                or k.lower().startswith("x-") or "flag" in k.lower() or "flag" in v.lower():
            rep.add(f"  {k}: {v[:300]}")
        scan_text(rep, f"header {k}", f"{k}: {v}", hits)
    rep.add("== Cookie ==")
    for sc in hd.get_all("Set-Cookie") or []:
        nv = sc.split(";")[0]
        if "=" in nv:
            n, v = nv.split("=", 1)
            rep.add(f"  {n}={v[:200]}")
            try_decode_cookie(rep, n, v)
    rep.add("== ページ本文 ==")
    _, links = analyze_html(rep, url, body, hits)

    assets = []
    for l in links:
        full = urllib.parse.urljoin(final, l)
        if full.startswith(origin) and re.search(r"\.(js|css|map|txt|json)(\?|$)", full):
            assets.append(full)
    other = sorted({urllib.parse.urljoin(final, l) for l in links if urllib.parse.urljoin(final, l).startswith(origin)} - set(assets))
    if other:
        rep.add("  同一オリジンのリンク: " + ", ".join(urllib.parse.urlsplit(x).path for x in other[:30]))
    rep.add("== JS / CSS ==")
    for full in sorted(set(assets))[:10]:
        r = cl.get(full)
        if not r:
            continue
        st, _, b, _ = r
        t = b.decode("utf-8", "replace")
        rep.add(f"[GET] {urllib.parse.urlsplit(full).path} → {st} {len(b)}B")
        scan_text(rep, full, t, hits)
        for m in re.finditer(r"/\*(.*?)\*/|(?<![:'\"\\])//\s*(\S.*)", t):
            c = (m.group(1) or m.group(2) or "").strip()
            if c and INTERESTING.search(c):
                rep.add(f"  !! コメント: {c[:200]}")
        for m in set(re.findall(r"['\"`](/(?:api|admin|flag|secret|internal|debug)[\w/\-.?=&]*)['\"`]", t)):
            rep.add(f"  !! JS 内のパス: {m}")
        if "sourceMappingURL" in t:
            rep.add("  !! sourceMappingURL あり → .map に元ソースが入っている可能性")
        if re.search(r"(?i)atob\(|eval\(|String\.fromCharCode|\\x[0-9a-f]{2}", t):
            rep.add("  !! 難読化/デコード処理あり（atob/eval/fromCharCode）→ 実行せず中身を読む")

    if not a.no_paths:
        rep.add("== よくあるパス（各1回 GET） ==")
        base_len = len(body)
        for p in PATHS:
            full = origin + p
            r = cl.get(full)
            if not r:
                continue
            st, h, b, fin = r
            same = abs(len(b) - base_len) < 16 and st == 200 and fin == final
            mark = "  " if st in (404, 403, 400, 405) or same else "!!"
            rep.add(f"  {mark} {p} → {st} {len(b)}B" + ("（トップと同じ: SPA/フォールバック）" if same else ""))
            if st == 200 and not same:
                t = b.decode("utf-8", "replace")
                scan_text(rep, p, t, hits)
                rep.add("     " + t[:300].replace("\n", " | "))
                if p == "/robots.txt":
                    for d in re.findall(r"(?im)^\s*(?:dis)?allow:\s*(\S+)", t)[:5]:
                        if d not in ("/", "*") and "*" not in d:
                            r2 = cl.get(origin + d)
                            if r2:
                                rep.add(f"  !! robots の {d} → {r2[0]} {len(r2[2])}B: " + r2[2][:200].decode('utf-8', 'replace').replace('\n', ' | '))
                                scan_text(rep, d, r2[2].decode("utf-8", "replace"), hits)
                if p == "/.git/HEAD" and b.startswith(b"ref:"):
                    rep.add("     → .git 公開。git-dumper 相当で取得（scope 内のみ）し、git log -p でフラグを探す")
            if st == 401:
                rep.add(f"     WWW-Authenticate: {h.get('WWW-Authenticate')}")

    rep.add(f"== まとめ: リクエスト {cl.n} 回 / FLAG 候補 {len(hits)} 件 ==")
    for hgt in sorted(hits):
        rep.add(f"  ★ {hgt}")
    rep.add("次の一手（候補）: Cookie/JWT の改ざん → ログインフォームに ' OR 1=1-- → パラメータの ../ や id 変更 → "
            "User-Agent/Referer/X-Forwarded-For ヘッダ → 隠しパスの中身。いずれも少数回・scope 内のみ")
    if a.chal:
        os.makedirs(os.path.join(a.chal, "work"), exist_ok=True)
        with open(os.path.join(a.chal, "work", "webrecon.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(rep.lines) + "\n")


if __name__ == "__main__":
    main()
