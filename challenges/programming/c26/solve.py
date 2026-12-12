#!/usr/bin/env python3
"""programming/c26: heapdump から鍵材料を復元 -> escrow に1回提示 -> pcap を AES-256-GCM 復号 -> TLV 解析。
通信先は scope.txt の programming-02.ctfd.contest だけ。発行鍵は work/session_key.txt に保存し再利用する。"""
import json, os, re, struct, sys, urllib.request
from Crypto.Cipher import AES
from scapy.all import rdpcap, TCP, Raw

HERE = os.path.dirname(os.path.abspath(__file__))
F = lambda n: os.path.join(HERE, "files", n)
URL = "http://programming-02.ctfd.contest/verify"
CACHE = os.path.join(HERE, "work", "session_key.txt")

h = open(F("heapdump.bin"), "rb").read()
q = lambda o: struct.unpack_from("<Q", h, o)[0]
BASE = 0x555555559000
# tcache_perthread_struct: counts[64] @0x10, entries[64] @0x90 (index 1 = chunk 0x30)
p, chunks = q(0x90 + 8), []
while p:
    o = p - BASE
    chunks.append(o)
    p = q(o) ^ (p >> 12)          # safe-linking
newest, target = chunks[0], chunks[1]
cache = h[0x2a0:0x2b0]            # recent_prefix_cache (malloc(16))
material = cache + h[target + 16:target + 32]

log = {n: int(s) for s, n in re.findall(r"session (\d+) nonce=(\w+)", open(F("session_log.txt")).read())}
sess = [(s, bytes.fromhex(n)) for n, s in log.items() if bytes.fromhex(n)[16:] == h[newest + 16:newest + 32]]
assert len(sess) == 1
sno, nonce = sess[0]
print("tcache:", [hex(c) for c in chunks], "session:", sno)
print("key material:", material.hex())

if os.path.exists(CACHE):
    skey = open(CACHE).read().strip()
else:
    req = urllib.request.Request(URL, data=json.dumps({"key": material.hex()}).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        body = urllib.request.urlopen(req, timeout=20).read()
    except urllib.error.HTTPError as e:
        body = e.read()
    res = json.loads(body)
    print("escrow:", res.get("status"), res.get("retry_after_seconds", ""))
    if res.get("status") != "OK":
        sys.exit(1)
    skey = res["session_key"]
    open(CACHE, "w").write(skey + "\n")

segs = {}
for pkt in rdpcap(F("capture.pcap")):
    if TCP in pkt and Raw in pkt:
        segs[pkt[TCP].seq] = bytes(pkt[Raw].load)
stream = b""
start = min(segs)
for s in sorted(segs):
    assert s == start + len(stream), "gap/overlap"
    stream += segs[s]
n = struct.unpack_from(">I", stream)[0]
blob = stream[4:4 + n]
assert len(blob) == n
pt = AES.new(bytes.fromhex(skey), AES.MODE_GCM, nonce=nonce[:12]).decrypt_and_verify(blob[:-16], blob[-16:])

i, recs = 0, []
while i < len(pt):
    t = pt[i]; i += 1
    ln = sh = 0
    while True:
        b = pt[i]; i += 1
        ln |= (b & 0x7f) << sh; sh += 7
        if not b & 0x80:
            break
    recs.append((t, pt[i:i + ln])); i += ln
for t, v in recs:
    print(hex(t), len(v), v[:100])
print("FLAG:", [v.decode() for t, v in recs if t == 4])
