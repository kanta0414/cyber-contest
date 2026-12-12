#!/usr/bin/env python3
"""AIS ログから対地速力 45 kn 超の移動を探す。 ~/ctf/.venv/bin/python -I solve.py"""
import collections, datetime as dt, functools, math, operator, os, zipfile

ZIP = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'files', 'dist.zip')


def checksum(s):
    return '%02X' % functools.reduce(operator.xor, s.encode(), 0)


def signed(v, n):
    return v - (1 << n) if v >> (n - 1) else v


def parse(line):
    _, tag, sentence = line.split('\\')
    tb, tc = tag.split('*')
    body, c = sentence[1:].split('*')
    if checksum(tb) != tc.upper() or checksum(body) != c.upper():
        return None
    bits = ''
    for ch in body.split(',')[5]:
        v = ord(ch) - 48
        bits += format(v - 8 if v > 40 else v, '06b')
    u = lambda a, n: int(bits[a:a + n], 2)
    t = int(dict(x.split(':') for x in tb.split(','))['c'])
    return u(8, 30), t, signed(u(89, 27), 27) / 600000, signed(u(61, 28), 28) / 600000


def nm(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371008.8 * math.asin(math.sqrt(h)) / 1852


ships = collections.defaultdict(set)   # 複数局の同一受信は set で除く
with zipfile.ZipFile(ZIP) as z:
    for name in sorted(n for n in z.namelist() if n.endswith('.nmea')):
        for line in z.read(name).decode('ascii').splitlines():
            r = parse(line)
            if r and abs(r[2]) <= 90 and abs(r[3]) <= 180:
                ships[r[0]].add((r[1], r[2], r[3]))

hits = []
for mmsi, s in ships.items():          # 2日分を通して時刻順に並べる
    track = sorted(s)
    for a, b in zip(track, track[1:]):
        d, sec = nm(a[1:], b[1:]), b[0] - a[0]
        v = d * 3600 / sec if sec else (math.inf if d > 0.1 else 0)
        if v > 45:
            hits.append((b[0], mmsi, d, sec, v))

for t, mmsi, d, sec, v in sorted(hits):
    print(mmsi, dt.datetime.fromtimestamp(t, dt.timezone.utc), f'{d:.2f} nm / {sec} s = {v:.1f} kn')
assert len({h[1] for h in hits}) == 1
t, mmsi = min(hits)[:2]
print('FLAG{%09d_%s}' % (mmsi, dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%H%M%S')))
