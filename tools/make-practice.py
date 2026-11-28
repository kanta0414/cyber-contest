#!/usr/bin/env python3
"""通し練習用のミニ問題を challenges/ に生成する。

usage: python3 tools/make-practice.py [--seed N]
正解は practice-answers.txt（リポジトリ直下、gitignore 済み）に書く。解く側は見ないこと。
"""
import argparse
import base64
import io
import os
import py_compile
import random
import string
import struct
import zipfile
import zlib

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def flag(rng):
    return "flag{" + "".join(rng.choice(string.ascii_lowercase + string.digits) for _ in range(16)) + "}"


def chal(genre, name, points, text):
    d = os.path.join(ROOT, "challenges", genre, name)
    os.makedirs(os.path.join(d, "files"), exist_ok=True)
    os.makedirs(os.path.join(d, "work"), exist_ok=True)
    with open(os.path.join(d, "README.md"), "w", encoding="utf-8") as f:
        f.write(f"# {name} ({genre})\n\n配点: {points}\nフラグ形式: flag{{...}}\n\n## 問題文\n\n{text}\n")
    open(os.path.join(d, "notes.md"), "a").close()
    return os.path.join(d, "files")


def png(w=8, h=8):
    raw = b"".join(b"\x00" + b"\xff\x00\x00" * w for _ in range(h))
    def c(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + c(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + c(b"IDAT", zlib.compress(raw)) + c(b"IEND", b"")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=None)
    rng = random.Random(ap.parse_args().seed)
    ans = {}

    # crypto: RSA, e=3, no padding, m^3 < n
    from Crypto.Util.number import getPrime, bytes_to_long
    f = flag(rng); ans["crypto/p-rsa"] = f
    p, q = getPrime(1024), getPrime(1024)
    c = pow(bytes_to_long(f.encode()), 3, p * q)
    out = chal("crypto", "p-rsa", 100, "公開鍵と暗号文を渡します。")
    open(os.path.join(out, "output.txt"), "w").write(f"n = {p*q}\ne = 3\nc = {c}\n")

    # crypto: repeating-key XOR (key length 4)
    f = flag(rng); ans["crypto/p-xor"] = f
    key = bytes(rng.randrange(256) for _ in range(4))
    out = chal("crypto", "p-xor", 100, "短い鍵で XOR しました。")
    open(os.path.join(out, "enc.bin"), "wb").write(bytes(b ^ key[i % 4] for i, b in enumerate(f.encode())))

    # forensics: zip appended to png
    f = flag(rng); ans["forensics/p-hidden"] = f
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("secret.txt", f)
    out = chal("forensics", "p-hidden", 150, "ただの画像です。")
    open(os.path.join(out, "image.png"), "wb").write(png() + buf.getvalue())

    # rev: compiled python checker
    f = flag(rng); ans["rev/p-check"] = f
    k = rng.randrange(1, 256)
    enc = [b ^ k ^ i for i, b in enumerate(f.encode())]
    out = chal("rev", "p-check", 150, "パスワードチェッカーです（Python 3.12 の .pyc）。")
    src = os.path.join(out, "_check.py")
    open(src, "w").write(
        f"E={enc!r}\nK={k}\nimport sys\ns=input('pw> ').encode()\n"
        "print('OK' if len(s)==len(E) and all(c^K^i==E[i] for i,c in enumerate(s)) else 'NG')\n")
    py_compile.compile(src, cfile=os.path.join(out, "check.pyc"))
    os.remove(src)

    # misc: layered encoding
    f = flag(rng); ans["misc/p-layers"] = f
    data = f.encode()
    for step in rng.sample(["b64", "hex", "b32", "rot13", "rev"] * 2, 6):
        if step == "b64": data = base64.b64encode(data)
        elif step == "hex": data = data.hex().encode()
        elif step == "b32": data = base64.b32encode(data)
        elif step == "rot13": data = data.decode().translate(str.maketrans(string.ascii_letters, string.ascii_lowercase[13:] + string.ascii_lowercase[:13] + string.ascii_uppercase[13:] + string.ascii_uppercase[:13])).encode()
        elif step == "rev": data = data[::-1]
    out = chal("misc", "p-layers", 50, "何重にもエンコードされています。")
    open(os.path.join(out, "data.txt"), "wb").write(data)

    with open(os.path.join(ROOT, "practice-answers.txt"), "w") as fp:
        fp.writelines(f"{k} {v}\n" for k, v in ans.items())
    print("generated:", ", ".join(ans))


if __name__ == "__main__":
    main()
