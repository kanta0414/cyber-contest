#!/usr/bin/env python3
"""画像の先頭ピクセルから LSB を抜き出して表示する（巨大 PNG でも一瞬）。

usage: ~/ctf/.venv/bin/python -I tools/lsb.py <画像>... [--bits 1] [--n 4000]
チャネル順 rgb / rgba / bgr、行優先(xy)・列優先(yx) の組み合わせを全部試し、印字可能な先頭部分を表示する。
注意: 全体の LSB 平均が 0 でも、先頭に短いメッセージだけ埋め込まれていることがある（例題 Misc）。
"""
import argparse
import re

import numpy as np
from PIL import Image

ORDERS = {"rgb": [0, 1, 2], "rgba": [0, 1, 2, 3], "bgr": [2, 1, 0], "r": [0], "g": [1], "b": [2], "a": [3]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("images", nargs="+")
    ap.add_argument("--bits", type=int, default=1, help="下位何ビット目まで使うか（1 なら LSB のみ）")
    ap.add_argument("--n", type=int, default=4000, help="先頭から読むピクセル数")
    a = ap.parse_args()
    for path in a.images:
        im = np.array(Image.open(path).convert("RGBA"))
        for scan, arr in (("xy", im), ("yx", im.transpose(1, 0, 2))):
            px = arr.reshape(-1, 4)[: a.n]
            for name, idx in ORDERS.items():
                for bit in range(a.bits):
                    bits = ((px[:, idx] >> bit) & 1).reshape(-1)
                    for msb in (True, False):
                        raw = np.packbits(bits, bitorder="big" if msb else "little").tobytes()
                        head = re.match(rb"[\x20-\x7e\r\n\t]{4,}", raw)
                        if head:
                            print(f"{path} [{scan},{name},bit{bit},{'msb' if msb else 'lsb'}first] {head.group().decode(errors='replace')[:200]}")


if __name__ == "__main__":
    main()
