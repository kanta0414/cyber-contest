"""himorogi: ミッション時計が上限(-1)に達したときだけ走る復号処理を静的に再現する。

ループ: key_{n+1} = permute_bits(key_n) ^ C   (f はGF(2)上のアフィン写像)
  初期 key = seed(TLM-SEQ), 実行回数 M = (2^64 - 1) - init_clock。
  f はビット置換(線形)+定数XOR なのでアフィン写像の M 乗を2進べき乗で計算できる。
最終 key を種に splitmix64 2系統を XOR した鍵列で 212 バイトの暗号文を復号する。
"""
import struct

MASK = (1 << 64) - 1
seed = 0x1e30cbb2d857f90b
init_clock = 0x00000000054a2fb1
C = 0x3d61108f81f034e3
perm = bytes.fromhex(
    "1f17302e2b250c0e392c1804371008383e1b3f1a193b151133273d03290b2f21"
    "36263a0923071d1322023c00281632050d20241e011412062d0a2a1c34350f31")
cipher = bytes.fromhex(
    "b71bc3b9e1f21bcc5c14d50a0dfd229010235a21c9cdb19f6017e7d8cc77f87f"
    "7a1d48426d831bfc877730855489f7fb5709eae283deaca538086bafcc0a3320"
    "2896b8b2639a55e27606c5ee756eba4fcfd8a962158ee959b28ac78f103265b1"
    "e4f2cf737808fd1f9f7a114b844550d017f4bebf0a1c36f319ec4b82295176dc"
    "6e7499125dbfcf1de0b68cffe8cce373b7898e906a0d05279e2328aa1dd2a5a0"
    "c1aefde95aebe40142dbb7d58e210fd0d203b95afbe7824639d1c0088e397a92"
    "ed37858f8b7ed1a97f189aad6bc46d0a75ccf2b7")

# --- 線形部分 P: 出力ビット perm[i] = 入力ビット i。各出力ビットの入力依存マスクを作る ---
P = [0] * 64
for i in range(64):
    P[perm[i]] |= (1 << i)

def lin_apply(mat, x):
    y = 0
    for o in range(64):
        if bin(mat[o] & x).count("1") & 1:
            y |= (1 << o)
    return y

def lin_compose(A, B):      # (A then... ) : return matrix of x->A(B(x))
    # out bit o of A(B(x)) depends on input bits: OR over k in A[o] of B[k]
    M = [0] * 64
    for o in range(64):
        m = 0
        a = A[o]
        k = 0
        while a:
            if a & 1:
                m ^= B[k]
            a >>= 1
            k += 1
        M[o] = m
    return M

IDENT = [1 << i for i in range(64)]

# アフィン写像 f(x) = P x ^ C を M 回合成。f^M(x) = A x ^ b を2進べき乗で求める。
def affine_pow(P, C, M):
    A = IDENT[:]; b = 0            # 恒等写像
    bP = P; bC = C                 # f^(2^k)
    while M:
        if M & 1:
            # 合成: new = bf ∘ A  => x -> bf(A x ^ b_acc)= bP(A x) ^ (bP(b_acc) ^ bC)
            b = lin_apply(bP, b) ^ bC
            A = lin_compose(bP, A)
        # bf = bf ∘ bf
        bC = lin_apply(bP, bC) ^ bC
        bP = lin_compose(bP, bP)
        M >>= 1
    return A, b

M = (MASK) - init_clock          # (2^64 - 1) - init_clock
A, b = affine_pow(P, C, M)
key = lin_apply(A, seed) ^ b
print("key =", hex(key))

def sm64(z):
    z &= MASK
    z = ((z ^ (z >> 30)) * 0xbf58476d1ce4e5b9) & MASK
    z = ((z ^ (z >> 27)) * 0x94d049bb133111eb) & MASK
    return z ^ (z >> 31)

def rotl(x, r):
    return ((x << r) | (x >> (64 - r))) & MASK

out = bytearray()
for k in range(1, (len(cipher) + 7) // 8 + 1):
    a = (rotl(key, 29) + k * 0xd1b54a32d192ed03) & MASK
    bb = (key ^ (k * 0x9e3779b97f4a7c15)) & MASK
    ks = sm64(a) ^ sm64(bb)
    kb = struct.pack("<Q", ks)
    base = (k - 1) * 8
    for j in range(8):
        if base + j < len(cipher):
            out.append(cipher[base + j] ^ kb[j])
print(bytes(out))
try:
    print(out.decode())
except Exception as e:
    print("decode err", e)
