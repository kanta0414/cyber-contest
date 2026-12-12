"""鍵を知らずに緑リストを統計的に推定し、targets.txt の各行が透かし入りかを判定する。

samples.txt は全行が透かし入り(鍵は不明)。各文脈(直前トークン)ごとに、
観測頻度 / ベースモデル期待頻度 の比が高い上位 GREEN_SIZE=128 語を「推定グリーンリスト」とする。
これを使って targets.txt の各行に wm.detect() と同じ z 統計量を計算し、閾値で判定する。
"""
import sys
sys.path.insert(0, "files")
import numpy as np
import wm

V = wm.V
GAMMA = wm.GAMMA
GREEN_SIZE = wm.GREEN_SIZE

base_probs = wm.base_probs()  # (V, V) 公開ベースモデル

samples = wm.load_texts("files/samples.txt")
targets = wm.load_texts("files/targets.txt")

# 文脈ごとの遷移回数を集計(samples.txt は全行が透かし入り)
counts = np.zeros((V, V), dtype=np.int64)
totals = np.zeros(V, dtype=np.int64)
for ids in samples:
    for a, b in zip(ids, ids[1:]):
        counts[a, b] += 1
        totals[a] += 1

# グリーン/レッドそれぞれで p_wm/p_base が取る定数倍率を、G がベース確率と無相関という仮定のもとで近似する
# (Z_wm/Z_base ≈ (1-GAMMA) + GAMMA*exp(DELTA) になる)
Z_ratio = (1 - GAMMA) + GAMMA * np.exp(wm.DELTA)
K_green = np.exp(wm.DELTA) / Z_ratio
K_red = 1.0 / Z_ratio

# 単純な比(count/expected)は期待値が極小のトークンでノイズに支配されるため、
# ポアソン尤度比 (count*log(K_green/K_red) - expected*(K_green-K_red)) の符号でランク付けする
mask = np.zeros((V, V), dtype=bool)
score = np.zeros((V, V))
for c in range(V):
    if totals[c] == 0:
        continue
    expected = base_probs[c] * totals[c]
    score[c] = counts[c] * np.log(K_green / K_red) - expected * (K_green - K_red)
    top = np.argsort(-score[c])[:GREEN_SIZE]
    mask[c, top] = True

print("文脈カバレッジ: 遷移あり", (totals > 0).sum(), "/", V, " 最小遷移数", totals[totals > 0].min() if (totals>0).any() else None)

zs = []
for ids in targets:
    hits = sum(mask[a, b] for a, b in zip(ids, ids[1:]))
    t = len(ids) - 1
    z = (hits - GAMMA * t) / np.sqrt(t * GAMMA * (1 - GAMMA))
    zs.append(z)
zs = np.array(zs)
print("z の分布: min=%.2f max=%.2f mean=%.2f" % (zs.min(), zs.max(), zs.mean()))
print(sorted(round(z, 1) for z in zs))

THRESH = 4.0
bits = [1 if z > THRESH else 0 for z in zs]
print("1の数:", sum(bits), "/", len(bits))

by = bytearray()
for i in range(0, len(bits), 8):
    byte = 0
    for b in bits[i:i + 8]:
        byte = (byte << 1) | b
    by.append(byte)
print(bytes(by))
try:
    print(bytes(by).decode())
except Exception as e:
    print("decode error", e)
