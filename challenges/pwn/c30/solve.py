#!/usr/bin/env python3
# c30: read_unlock_code は splitmix64 ストリーム暗号で FLAG_CT を復号する。
# 鍵シード = 整備区分コード定数 0x4d6e74436f6465（バイナリ内に即値で埋め込み）。
# → バイナリを実行せず、FLAG_CT をオフラインで復号できる。
# FLAG_CT: objdump -s -j .rodata fire_control の 0x480020 から 0x24 バイト
M = (1 << 64) - 1
ct = bytes.fromhex("092e51db7bc5d35a7b86a0628e1644a7"
                   "95669517ea00cad0cf543b883c19fd39"
                   "891dfbbd")
seed = 0x4d6e74436f6465
z = seed
out = bytearray()
for b in ct:
    z = (z + 0x9e3779b97f4a7c15) & M
    x = z
    x = ((x ^ (x >> 30)) * 0xbf58476d1ce4e5b9) & M
    x = ((x ^ (x >> 27)) * 0x94d049bb133111eb) & M
    x = x ^ (x >> 31)
    out.append(b ^ (x & 0xFF))
print(out.decode())
