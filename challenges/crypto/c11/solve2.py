"""solve.py の改良: 推定グリーンリストを、透かし入りと判定した targets も学習に加えて反復推定する。
各行の判定は、厳密な softmax の対数尤度比 sum log(p_wm_est/p_base) でも確認する。"""
import sys
sys.path.insert(0, "files")
import numpy as np
import wm

V, GAMMA, GS, DELTA = wm.V, wm.GAMMA, wm.GREEN_SIZE, wm.DELTA
logits = wm.base_logits()
P0 = wm.softmax(logits)
samples = wm.load_texts("files/samples.txt")
targets = wm.load_texts("files/targets.txt")

def counts_of(texts):
    C = np.zeros((V, V))
    for ids in texts:
        for a, b in zip(ids, ids[1:]):
            C[a, b] += 1
    return C

def estimate_mask(C):
    tot = C.sum(1)
    mask = np.zeros((V, V), bool)
    for c in range(V):
        # 現在のマスクで厳密な p_wm を計算しながら座標降下(数回)
        g = np.argsort(-(C[c] * DELTA - tot[c] * P0[c] * (np.exp(DELTA) - 1) / ((1 - GAMMA) + GAMMA * np.exp(DELTA))))[:GS]
        m = np.zeros(V, bool); m[g] = True
        for _ in range(3):
            p = wm.softmax(logits[c] + DELTA * m)
            # 各トークンを green にしたときの対数尤度の寄与差(正規化項は現在値で近似)
            Z = np.exp(logits[c] + DELTA * m).sum()
            gain = C[c] * DELTA - tot[c] * np.exp(logits[c]) * (np.exp(DELTA) - 1) / Z
            g = np.argsort(-gain)[:GS]
            m = np.zeros(V, bool); m[g] = True
        mask[c] = m
    return mask

def classify(mask):
    Pw = wm.softmax(logits + DELTA * mask)
    zs, llr = [], []
    for ids in targets:
        h = sum(mask[a, b] for a, b in zip(ids, ids[1:])); t = len(ids) - 1
        zs.append((h - GAMMA * t) / np.sqrt(t * GAMMA * (1 - GAMMA)))
        llr.append(sum(np.log(Pw[a, b] / P0[a, b]) for a, b in zip(ids, ids[1:])))
    return np.array(zs), np.array(llr)

def to_text(bits):
    out = bytearray()
    for i in range(0, len(bits), 8):
        v = 0
        for b in bits[i:i+8]: v = v * 2 + b
        out.append(v)
    return bytes(out)

Cs = counts_of(samples)
mask = estimate_mask(Cs)
for it in range(6):
    zs, llr = classify(mask)
    bits = [int(x > 0) for x in llr]
    print(it, "ones", sum(bits), to_text(bits), "llr gap:", sorted(llr)[:3], "min|llr|=%.1f" % np.abs(llr).min())
    wmt = [t for t, b in zip(targets, bits) if b]
    mask = estimate_mask(Cs + counts_of(wmt))
order = np.argsort(np.abs(llr))[:12]
print("自信の低い行:", [(int(i), round(float(llr[i]), 1)) for i in order])
