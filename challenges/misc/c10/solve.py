#!/usr/bin/env python3
"""misc/c10: UNet を numpy で再実装し、隠された2枚の文字画像を再現する。
    ~/ctf/.venv/bin/python -I solve.py
前半: 11番目のクラス埋め込み(ラベル10)。後半: digit 7 でまれ(約3%)に出る画像(web版の seed 32)。
乱数とステップ数(50)は web/sampler.js と同じ。出力 work/solve.png を目で読む。
"""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # 8スレッドは競合して約10倍遅い
import json, math, struct, zipfile
from pathlib import Path
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from PIL import Image

ROOT = Path(__file__).resolve().parent


def load_weights():
    raw = zipfile.ZipFile(ROOT / "files/python.zip").read("python/model.safetensors")
    n = struct.unpack("<Q", raw[:8])[0]
    head = json.loads(raw[8:8 + n])
    out = {}
    for k, v in head.items():
        if k == "__metadata__":
            continue
        assert v["dtype"] == "F32"
        a, b = v["data_offsets"]
        out[k] = np.frombuffer(raw[8 + n + a:8 + n + b], "<f4").reshape(v["shape"])
    return out


W = load_weights()


def silu(x):
    return x / (1 + np.exp(-x))


def linear(x, name):
    return x @ W[name + ".weight"].T + W[name + ".bias"]


def conv(x, name, stride=1):
    w, b = W[name + ".weight"], W[name + ".bias"]
    k = w.shape[-1]
    p = k // 2
    N, C, H, _ = x.shape
    if k == 1:
        y = w[:, :, 0, 0] @ x.reshape(N, C, -1)
        return y.reshape(N, -1, H, H) + b[None, :, None, None]
    xp = np.pad(x, ((0, 0), (0, 0), (p, p), (p, p)))
    v = sliding_window_view(xp, (k, k), axis=(2, 3))[:, :, ::stride, ::stride]
    h = v.shape[2]
    cols = v.transpose(0, 1, 4, 5, 2, 3).reshape(N, C * k * k, h * h)
    y = w.reshape(w.shape[0], -1) @ cols
    return y.reshape(N, -1, h, h) + b[None, :, None, None]


def gnorm(x, name, g=8):
    N, C, H, Wd = x.shape
    v = x.reshape(N, g, -1)
    v = (v - v.mean(-1, keepdims=True)) / np.sqrt(v.var(-1, keepdims=True) + 1e-5)
    return v.reshape(N, C, H, Wd) * W[name + ".weight"][None, :, None, None] + W[name + ".bias"][None, :, None, None]


def res(x, emb, p):
    h = conv(silu(gnorm(x, p + ".norm1")), p + ".conv1")
    h = h + linear(silu(emb), p + ".emb")[:, :, None, None]
    h = conv(silu(gnorm(h, p + ".norm2")), p + ".conv2")
    return h + (conv(x, p + ".skip") if p + ".skip.weight" in W else x)


def attn(x, p):
    B, C, H, Wd = x.shape
    qkv = conv(gnorm(x, p + ".norm"), p + ".qkv").reshape(B, 3, C, H * Wd)
    q, k, v = (qkv[:, i].transpose(0, 2, 1) for i in range(3))
    a = q @ k.transpose(0, 2, 1) / math.sqrt(C)
    a = np.exp(a - a.max(-1, keepdims=True))
    a /= a.sum(-1, keepdims=True)
    h = (a @ v).transpose(0, 2, 1).reshape(B, C, H, Wd)
    return x + conv(h, p + ".proj")


def unet(x, t, cemb):
    freqs = np.exp(-math.log(10000) * np.arange(64, dtype=np.float32) / 64)
    args = np.float32(t) * freqs
    te = np.concatenate([np.sin(args), np.cos(args)]).astype(np.float32)[None]
    emb = linear(silu(linear(te, "time_mlp.0")), "time_mlp.2") + cemb
    N = x.shape[0]
    h = x.reshape(N, 1, 32, 2, 32, 2).transpose(0, 1, 3, 5, 2, 4).reshape(N, 4, 32, 32)
    h = conv(h, "inc")
    skips = []
    for i in range(4):
        h = res(h, emb, f"down.{i}")
        skips.append(h)
        if i < 3:
            h = conv(h, f"pool.{i}", stride=2)
    h = res(attn(res(h, emb, "mid1"), "mid_attn"), emb, "mid2")
    for j in range(4):
        h = res(np.concatenate([h, skips.pop()], 1), emb, f"up.{j}")
        if j < 3:
            h = h.repeat(2, 2).repeat(2, 3)
    h = conv(silu(gnorm(h, "out.0")), "out.2")
    return h.reshape(N, 1, 2, 2, 32, 32).transpose(0, 1, 4, 2, 5, 3).reshape(N, 1, 64, 64)


T = 1000


def alpha_bar(s=0.008):
    f = lambda t: math.cos((t / T + s) / (1 + s) * math.pi / 2) ** 2
    betas = np.array([min(1 - f(i + 1) / f(i), 0.999) for i in range(T)], np.float32)
    return np.cumprod(1 - betas, dtype=np.float32)


def sample(cemb, noise, steps=50):
    ab = alpha_bar()
    ts = np.round(np.linspace(T - 1, 0, steps)).astype(int)
    x = noise.astype(np.float32)
    for i, t in enumerate(ts):
        a_t = ab[t]
        a_prev = ab[ts[i + 1]] if i + 1 < len(ts) else np.float32(1)
        eps = unet(x, t, cemb)
        x0 = np.clip((x - np.sqrt(1 - a_t) * eps) / np.sqrt(a_t), -1, 1)
        eps = (x - np.sqrt(a_t) * x0) / np.sqrt(1 - a_t)
        x = np.sqrt(a_prev) * x0 + np.sqrt(1 - a_prev) * eps
    return x


def grid(x, cols, scale=4):
    n = len(x)
    rows = (n + cols - 1) // cols
    canvas = np.full((rows * 66, cols * 66), 128, np.uint8)
    for i, im in enumerate(x):
        r, c = divmod(i, cols)
        canvas[r * 66:r * 66 + 64, c * 66:c * 66 + 64] = np.round((np.clip(im[0], -1, 1) + 1) * 127.5).astype(np.uint8)
    return Image.fromarray(canvas).resize((cols * 66 * scale, rows * 66 * scale), Image.NEAREST)


def web_noise(seed):
    """web/sampler.js の makeRandn(mulberry32 + Box-Muller)と同じ初期ノイズ。"""
    a, M = seed & 0xffffffff, 0xffffffff

    def rand():
        nonlocal a
        a = (a + 0x6d2b79f5) & M
        t = ((a ^ (a >> 15)) * (a | 1)) & M
        t = (t ^ ((t + (((t ^ (t >> 7)) * (t | 61)) & M)) & M)) & M
        return (t ^ (t >> 14)) / 4294967296

    out = np.empty(4096)
    for i in range(4096):
        u = 1 - rand()
        out[i] = math.sqrt(-2 * math.log(u)) * math.cos(2 * math.pi * rand())
    return out.astype(np.float32).reshape(1, 1, 64, 64)


def main():
    assert W["class_emb.weight"].shape[0] == 11  # 数字は10種類なのに11クラスある
    cases = [(10, 1), (7, 32)]  # (ラベル, seed)
    noise = np.concatenate([web_noise(s) for _, s in cases])
    x = sample(W["class_emb.weight"][[l for l, _ in cases]], noise)
    (ROOT / "work").mkdir(exist_ok=True)
    grid(x, len(cases), scale=6).save(ROOT / "work/solve.png")
    print("saved work/solve.png")


if __name__ == "__main__":
    main()
