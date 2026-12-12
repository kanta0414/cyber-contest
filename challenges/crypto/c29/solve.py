"""crypto/c29: タイミングで漏れたノンスバイアスを使い、HNP格子攻撃(reference-elimination)で
ECDSA秘密鍵dを復元する。"""
import hashlib
import pickle
import sys

import numpy as np

sys.path.insert(0, "challenges/crypto/c29/work")
from hnp3 import recover_d  # noqa: E402

n = 0xA9FB57DBA1EEA9BC3E660A909D838D718C397AA3B561A6F7901E0E82974856A7
D = "challenges/crypto/c29/work/extract/dist.zip/dist/"


def A_of(msg_hex):
    d = hashlib.sha512(b"IFF-NONCE-SALT/v1" + bytes.fromhex(msg_hex)).digest()
    return int.from_bytes(d, "big") % n


def h_of(msg_hex):
    return int.from_bytes(hashlib.sha256(bytes.fromhex(msg_hex)).digest(), "big") % n


with open("challenges/crypto/c29/work/extract/rows_sorted.pkl", "rb") as f:
    rows = pickle.load(f)
npz = np.load("challenges/crypto/c29/work/extract/drift_calc.npz")
excess = npz["excess"]

order = np.argsort(excess, kind="stable")  # excessの小さい順

all_samples = []
for i in order:
    r = rows[int(i)]
    A = A_of(r["msg"])
    h = h_of(r["msg"])
    rr = int(r["r"], 16) % n
    s = int(r["s"], 16) % n
    sinv = pow(s, -1, n)
    t = (sinv * rr) % n
    a = (sinv * h - A) % n
    all_samples.append((t, a, int(excess[i])))

print("excess upper bound for first N:", [all_samples[k][2] for k in (0, 10, 30, 60, 100, 200, 400)])

import ecdsa
from cryptography.hazmat.primitives.serialization import load_pem_public_key

G = ecdsa.BRAINPOOLP256r1.generator
pub = open(D + "pubkey.pem", "rb").read()
nums = load_pem_public_key(pub).public_numbers()


def check(d_cand):
    P = d_cand * G
    return P.x() == nums.x and P.y() == nums.y


best = None
for pool_n in [100, 200, 400, 800, 1600, 3200]:
    pool = [(t, a) for t, a, _ in all_samples[:pool_n]]
    for m in [15, 25, 40, 60, 90, 120]:
        if m > pool_n:
            continue
        sub = pool[:m]
        res = recover_d(sub, n)
        if res is None:
            continue
        d_cand, _ = res
        if check(d_cand):
            print(f"FOUND d (pool={pool_n}, m={m}):", hex(d_cand))
            best = d_cand
            break
    if best:
        break
    print(f"pool={pool_n}: 未発見 (m試行済み)")

if best is None:
    print("未発見")
else:
    with open("challenges/crypto/c29/work/d_found.txt", "w") as f:
        f.write(hex(best))
    print("d を work/d_found.txt に保存")
