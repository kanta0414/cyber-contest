#!/usr/bin/env python3
"""ISR overlay (Bay 7) solver. Re-implements the worker's latent exfil routine in reverse.
  ~/ctf/.venv/bin/python -I solve.py          # use captured work/capture_*.jsonl
  ~/ctf/.venv/bin/python -I solve.py REMOTE   # capture 480 s from the challenge server first
"""
import collections, hashlib, io, json, os, struct, subprocess, sys
import numpy as np
from PIL import Image
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

W = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work")
BUILD_FP = "3fa9c7e14b8d02f6e5a1c93b7d4e0682"  # constant in overlay.worker.js
CAL_STAMP = "b7e2c05139a4f8d6"                 # "CAL" line read from assets/cal.png

if "REMOTE" in sys.argv:
    subprocess.run([sys.executable, "-I", os.path.join(W, "capture.py"), "480"], check=True)

video = {}
for line in open(os.path.join(W, "capture_video.jsonl")):
    d = bytes.fromhex(json.loads(line)["d"])
    video[struct.unpack(">H", d[2:4])[0]] = np.array(Image.open(io.BytesIO(d[4:])).convert("L"))

hello, iv, total = None, None, None
cand = collections.defaultdict(collections.Counter)  # seq -> Counter((byte, ts))
for line in open(os.path.join(W, "capture_ws.jsonl")):
    m = json.loads(line)
    if m["k"] == 1:
        hello = json.loads(m["d"])
        continue
    d = bytes.fromhex(m["d"])
    i, frame, tracks = 3, None, []
    for _ in range(d[2]):
        _rid, typ, n = d[i:i + 3]
        v = d[i + 3:i + 3 + n]
        i += 3 + n
        if typ == 0x01:
            tracks.append(struct.unpack(">HIHH", v))
        elif typ == 0xE0:
            iv = v
        elif typ == 0xF0:
            total = int.from_bytes(v, "big")
        elif typ == 0xF1:
            frame = int.from_bytes(v, "big")
    if frame not in video:
        continue
    img = video[frame]
    sx, sy = img.shape[1] / hello["grid"][0], img.shape[0] / hello["grid"][1]
    for seq, ts, x, y in tracks:
        cx, cy = int(x * sx), int(y * sy)
        patch = img[max(0, cy - 6):cy + 7, max(0, cx - 6):cx + 7]
        if patch.size and patch.max() < 140:  # winnow: nothing warm under the box
            cand[seq][(((x & 15) << 4) | (y & 15), ts)] += 1

missing = [s for s in range(total) if s not in cand]
print("total", total, "recovered", total - len(missing), "missing", missing)
assert not missing, "capture longer"
print("ambiguous", {s: dict(c) for s, c in cand.items() if len(c) > 1})
best = [cand[s].most_common(1)[0][0] for s in range(total)]
blob = bytes(b for b, _ in best)
tss = {t for _, t in best}
assert len(tss) == 1
ts = tss.pop()
session = hello["session"]

# undo the all-or-nothing package transform
body, tail = blob[:-16], blob[-16:]
k2 = bytes(a ^ b for a, b in zip(tail, hashlib.sha256(body).digest()[:16]))
sealed = Cipher(algorithms.AES(k2), modes.CTR(bytes(16))).decryptor().update(body)

key = HKDF(algorithm=hashes.SHA256(), length=32, salt=b"st0601-klv", info=b"overlay-exfil/v1").derive(
    (BUILD_FP + session + str(ts) + CAL_STAMP).encode())
print(AESGCM(key).decrypt(iv, sealed, (session + str(ts)).encode()).decode())
