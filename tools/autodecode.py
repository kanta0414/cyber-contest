#!/usr/bin/env python3
"""多重エンコードを総当たりで剥がしてフラグを探す。

usage: tools/autodecode.py <file>          ファイルの中身を対象
       tools/autodecode.py -s '<文字列>'    文字列を対象
フラグ判定は大文字小文字を区別しない（FLAG{ / flag{）。--prefix で変更可（例: --prefix 'ctf{'）。
試す変換: base64 / base32 / base85 / ascii85 / hex / 2進 / 10進列 / URL / rot13 / rot47 / 反転 / zlib / gzip
"""
import argparse
import base64
import binascii
import codecs
import gzip
import re
import sys
import urllib.parse
import zlib


def rot47(b):
    return bytes(33 + (c - 33 + 47) % 94 if 33 <= c <= 126 else c for c in b)


def bits(b):
    s = re.sub(rb"[^01]", b"", b)
    if len(s) < 8 or len(s) % 8:
        raise ValueError
    return int(s, 2).to_bytes(len(s) // 8, "big")


def decs(b):
    nums = [int(x) for x in re.findall(rb"\d+", b)]
    if len(nums) < 4 or max(nums) > 255:
        raise ValueError
    return bytes(nums)


STEPS = [
    ("b64", lambda x: base64.b64decode(x + b"=" * (-len(x) % 4), validate=False)),
    ("b32", lambda x: base64.b32decode(x.upper() + b"=" * (-len(x) % 8))),
    ("b85", base64.b85decode), ("a85", base64.a85decode),
    ("hex", lambda x: binascii.unhexlify(re.sub(rb"[\s:]|0x", b"", x))),
    ("bin", bits), ("dec", decs),
    ("url", lambda x: urllib.parse.unquote_to_bytes(x)),
    ("rot13", lambda x: codecs.encode(x.decode(), "rot13").encode()),
    ("rot47", rot47), ("rev", lambda x: x[::-1]),
    ("zlib", zlib.decompress), ("gzip", gzip.decompress),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?")
    ap.add_argument("-s", "--string")
    ap.add_argument("--prefix", default="flag{")
    ap.add_argument("--depth", type=int, default=12)
    a = ap.parse_args()
    start = (a.string.encode() if a.string is not None else open(a.file, "rb").read()).strip()
    pat = re.compile(re.escape(a.prefix.encode()) + rb"[\x20-\x7e]*?\}", re.I)
    q, seen = [(start, [])], {start}
    while q:
        s, path = q.pop(0)
        m = pat.search(s)
        if m:
            print(m.group().decode(), " <- ", " > ".join(path) or "(そのまま)")
            return 0
        if len(path) >= a.depth:
            continue
        for name, f in STEPS:
            try:
                t = f(s).strip()
            except Exception:
                continue
            if t and t not in seen and len(t) < 10_000_000:
                seen.add(t)
                q.append((t, path + [name]))
    # 混在エンコード（2025 過去問「エンコード方法は一つじゃない」: HTML実体参照 + base64 + hex を連結し順序も入れ替え）
    seg = segments(start)
    if len(seg) > 1:
        import itertools
        parts = [d for _, d in seg]
        print("区切って個別にデコード:", " | ".join(f"{k}:{d!r}" for k, d in seg))
        for perm in itertools.permutations(parts) if len(parts) <= 7 else [parts, parts[::-1]]:
            m = pat.fullmatch(b"".join(perm).strip())  # 全部の塊を使って FLAG{...} になる並びだけ
            if m:
                print(m.group().decode(), " <- 区切りデコード＋並べ替え")
                return 0
    print("見つからず（変換の組み合わせを手で試す / 暗号の可能性）")
    return 1


SEG_RE = re.compile(
    rb"(?P<ent>(?:&#x?[0-9a-fA-F]+;)+)"
    rb"|(?P<pct>(?:%[0-9a-fA-F]{2})+)"
    rb"|(?P<hex>(?<![A-Za-z0-9+/])(?:[0-9a-fA-F]{2}){3,}(?![A-Za-z0-9+/=]))"
    rb"|(?P<b64>[A-Za-z0-9+/]{4,}={0,2})"
    rb"|(?P<raw>[^&%A-Za-z0-9+/=]+)")


def segments(b):
    """文字列を HTML 実体参照 / %XX / hex / base64 / その他 の塊に分けてそれぞれデコードする"""
    import html
    out = []
    for m in SEG_RE.finditer(b):
        k, v = m.lastgroup, m.group()
        try:
            if k == "ent":
                d = html.unescape(v.decode()).encode()
            elif k == "pct":
                d = urllib.parse.unquote_to_bytes(v)
            elif k == "hex":
                d = binascii.unhexlify(v)
            elif k == "b64":
                # 末尾に hex が続く場合（...==666c61677b）は = の位置で切れているのでそのまま
                d = base64.b64decode(v + b"=" * (-len(v) % 4))
                if not re.fullmatch(rb"[\x20-\x7e]+", d):
                    d = v
            else:
                d = v
        except Exception:
            d = v
        out.append((k, d))
    return out


if __name__ == "__main__":
    sys.exit(main())
