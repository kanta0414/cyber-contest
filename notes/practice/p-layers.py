# 候補デコードを貪欲に試し flag{ が出るまで剥がす（BFS）
import base64, binascii, codecs, pathlib
start = pathlib.Path(__file__).with_name("files").joinpath("data.txt").read_bytes().strip()
def steps(s):
    for name, f in [("b64", base64.b64decode), ("b32", base64.b32decode), ("hex", binascii.unhexlify),
                    ("rot13", lambda x: codecs.encode(x.decode(), "rot13").encode()), ("rev", lambda x: x[::-1])]:
        try: yield name, f(s)
        except Exception: pass
q, seen = [(start, [])], {start}
while q:
    s, path = q.pop(0)
    if s.startswith(b"flag{"): print(s.decode(), path); break
    if len(path) < 10:
        for name, t in steps(s):
            if t not in seen: seen.add(t); q.append((t, path + [name]))
