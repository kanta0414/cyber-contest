#!/usr/bin/env python3
"""usage: tools/quickwins.py <challenges/genre/name>
AI を呼ぶ前に試す、数秒で終わる定番パターンの自動解法。通信しない。当たれば候補を出すだけ（検証は人間/AI）。
- 繰り返し鍵 XOR（鍵長 1〜32、フラグ接頭辞を既知平文として鍵を推定）
- 単一バイト XOR の全探索
- RSA: n,e,c を拾って 小さい e（暗号文が n より小さい）の整数 e 乗根 / n が素数 / p,q 同梱
"""
import os, re, sys, pathlib

PFX = os.environ.get("FLAG_PREFIX", "flag").encode() + b"{"
FLAG = re.compile(re.escape(PFX) + rb"[A-Za-z0-9_\-!?@.]{8,200}\}")


def iroot(x, k):
    lo, hi = 0, 1 << (x.bit_length() // k + 2)
    while lo < hi:
        m = (lo + hi + 1) // 2
        if m ** k <= x: lo = m
        else: hi = m - 1
    return lo


def l2b(n):
    return n.to_bytes((n.bit_length() + 7) // 8 or 1, "big")


def xor_tries(data):
    out = []
    for b in range(256):
        m = FLAG.search(bytes(x ^ b for x in data))
        if m: out.append(f"単一バイトXOR key=0x{b:02x}: {m.group().decode()}")
    for start in range(0, max(1, len(data) - len(PFX) + 1)):
        for klen in range(1, 33):
            if start + len(PFX) > len(data): break
            key = [None] * klen
            ok = True
            for i, p in enumerate(PFX):
                j = (start + i) % klen; v = data[start + i] ^ p
                if key[j] is not None and key[j] != v: ok = False; break
                key[j] = v
            if not ok or None in key: continue
            pt = bytes(c ^ key[i % klen] for i, c in enumerate(data))
            m = FLAG.search(pt)
            if m: out.append(f"繰り返しXOR keylen={klen} key={bytes(key).hex()}: {m.group().decode()}")
        if out: break
    return out


def rsa_tries(text):
    v = {k.lower(): int(x) for k, x in re.findall(r"\b([nNeEcCpPqQ])\s*[=:]\s*(\d+)", text)}
    if not {"n", "e", "c"} <= v.keys(): return []
    n, e, c, out = v["n"], v["e"], v["c"], []
    r = iroot(c, e)
    if r ** e == c: out.append(f"RSA 小さいe（e乗根）: {l2b(r)!r}")
    for p, q in ([(v["p"], v["q"])] if {"p", "q"} <= v.keys() else []) + ([(n, None)] if pow(2, n - 1, n) == 1 else []):
        phi = (p - 1) * (q - 1) if q else n - 1
        try: out.append(f"RSA 秘密鍵計算: {l2b(pow(c, pow(e, -1, phi), n))!r}")
        except ValueError: pass
    return out


def main(d):
    files = [f for f in pathlib.Path(d, "files").rglob("*") if f.is_file()]
    found = []
    for f in files:
        data = f.read_bytes()
        if len(data) > 2_000_000: continue
        found += [f"{f.name}: {r}" for r in rsa_tries(data.decode("latin-1"))]
        printable = sum(32 <= b < 127 or b in (9, 10, 13) for b in data) / max(1, len(data))
        if len(data) <= 4096 and printable < 0.95: found += [f"{f.name}: {r}" for r in xor_tries(data)]
    print("\n".join(dict.fromkeys(found)) or "（候補なし）")


if __name__ == "__main__":
    main(sys.argv[1].rstrip("/"))
