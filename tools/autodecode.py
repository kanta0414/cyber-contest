#!/usr/bin/env python3
# usage: tools/autodecode.py <file>  — b64/b32/hex/rot13/反転 を総当たりで剥がし FLAG_PREFIX{ を探す（既定 flag）
import base64, binascii, codecs, os, pathlib
import sys; start = pathlib.Path(sys.argv[1]).read_bytes().strip()
def steps(s):
    for name, f in [("b64", base64.b64decode), ("b32", base64.b32decode), ("hex", binascii.unhexlify),
                    ("rot13", lambda x: codecs.encode(x.decode(), "rot13").encode()), ("rev", lambda x: x[::-1])]:
        try: yield name, f(s)
        except Exception: pass
q, seen = [(start, [])], {start}
while q:
    s, path = q.pop(0)
    if s.startswith(os.environ.get("FLAG_PREFIX", "flag").encode() + b"{"): print(s.decode(), path); break
    if len(path) < 10:
        for name, t in steps(s):
            if t not in seen: seen.add(t); q.append((t, path + [name]))
