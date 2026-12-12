#!/usr/bin/env python3
"""c21: 鍵材料は令和8年版防衛白書コラム(nc025000.html)から、時刻は cron.log の傾向から探索する。"""
import datetime
import itertools
import re
from pathlib import Path

from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

M = 2**64
A = 6364136223846793005
C = 1442695040888963407

# 出典: https://www.mod.go.jp/j/press/wp/wp2026/html/nc025000.html
BASES = ["厚木基地", "厚木航空基地"]
HOSPITALS = ["東京都立広尾病院", "広尾病院"]
ROUTES = ["一般国道246号", "国道246号", "一般国道246号線", "国道246号線"]
PHOTOS = ["photo030145"]
RELAYS = ["硫黄島"]


def mix(state, value):
    for b in value.encode("utf-8"):
        state = (state + b) % M
        state = (A * state + C) % M
    return state


def derive(state, ts):
    state = mix(state, str(ts))
    key = b""
    for _ in range(4):
        state = (A * state + C) % M
        key += state.to_bytes(8, "big")
    return key


data = (Path(__file__).parent / "files" / "route_20261115.enc").read_bytes()
iv, ct = data[:16], data[16:]
jst = datetime.timezone(datetime.timedelta(hours=9))
t0 = int(datetime.datetime(2026, 11, 15, 3, 0, 0, tzinfo=jst).timestamp())
# cron.log は毎日 03:00:00〜03:04:59。余裕を持って前後 10 分
window = range(t0 - 600, t0 + 900)

for combo in itertools.product(BASES, HOSPITALS, ROUTES, PHOTOS, RELAYS):
    prefix = 0
    for v in combo:
        prefix = mix(prefix, v)
    for ts in window:
        try:
            pt = unpad(AES.new(derive(prefix, ts), AES.MODE_CBC, iv).decrypt(ct), 16)
            text = pt.decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            continue
        if re.search(r"FLAG\{", text):
            print("keys:", combo)
            print("time:", datetime.datetime.fromtimestamp(ts, jst).isoformat())
            print(text)
            raise SystemExit(0)
raise SystemExit("not found")
