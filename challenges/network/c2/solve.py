#!/usr/bin/env python3
"""c2: mnt-pc14 (10.20.10.114) -> 未許可2宛先へのビーコン間隔(約30秒=0 / 約90秒=1)を8bitで復号。"""
import csv, datetime as dt, io, os, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
C2 = {"198.51.100.211", "203.0.113.77"}  # 許可リストにも変更管理台帳にもない宛先
with zipfile.ZipFile(os.path.join(HERE, "files", "flowlogs.zip")) as z:
    name = next(n for n in z.namelist() if n.endswith("flows_20261014.csv"))
    rows = list(csv.DictReader(io.TextIOWrapper(z.open(name), "utf-8")))
hits = [r for r in rows if r["dst_ip"] in C2]
assert {r["src_ip"] for r in hits} == {"10.20.10.114"}
ts = sorted(dt.datetime.fromisoformat(r["start_time"]) for r in hits)
bits = "".join("1" if (b - a).total_seconds() > 60 else "0" for a, b in zip(ts, ts[1:]))
assert len(bits) % 8 == 0
print(bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)).decode())
