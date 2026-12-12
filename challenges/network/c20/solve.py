#!/usr/bin/env python3
"""c20: 社外側pcapをプロキシの鍵ログで復号し、報告POSTが載ったTLS接続の実際の鍵交換群を確認する。"""
import os, re, subprocess, tempfile, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
tmp = tempfile.mkdtemp()
with zipfile.ZipFile(os.path.join(HERE, "files", "pqc_audit.zip")) as z:
    data = {os.path.basename(n): z.read(n) for n in z.namelist() if not n.endswith("/")}
pcap, keys = os.path.join(tmp, "outside.pcap"), os.path.join(tmp, "keys.txt")
open(pcap, "wb").write(data["outside.pcap"])
open(keys, "wb").write(data["keylog_px01.txt"] + b"\n" + data["keylog_px02.txt"])

def tshark(*args):
    cmd = ["tshark", "-r", pcap, "-o", "tls.keylog_file:" + keys, *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout

def fields(flt, *names):
    args = ["-Y", flt, "-T", "fields"]
    for n in names:
        args += ["-e", n]
    return [line.split("\t") for line in tshark(*args).splitlines()]

group = {s: int(g) for s, g in fields("tls.handshake.type==2", "tcp.stream",
                                      "tls.handshake.extensions_key_share_group") if g}
weak = []
for (stream,) in fields('http.request.method=="POST" && http.request.uri=="/report/submit"', "tcp.stream"):
    text = tshark("-q", "-z", f"follow,tls,ascii,{stream}")
    receipt = re.findall(r'class="rc">([^<]+)<', text)
    dept = re.findall(r"dept_code=([\w-]+)", text)
    print(f"stream={stream} group={group[stream]} dept={dept} receipt={receipt}")
    if group[stream] != 4588:  # 4588 = X25519MLKEM768
        weak += receipt
assert len(weak) == 1, weak
print("FLAG{%s}" % weak[0])
