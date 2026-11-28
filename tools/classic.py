#!/usr/bin/env python3
"""古典暗号の総当たり。フラグ形式（既定 FLAG{）を既知平文として使う。

usage: python3 -I tools/classic.py '<暗号文>' [--prefix FLAG] [--words /usr/share/dict/words]
試すもの:
  - シーザー / ROT（全26通り）、ROT47、Atbash
  - ヴィジュネル: 先頭の既知平文から鍵の先頭を逆算し、辞書から「その文字で始まる英単語」を鍵として試す
    （公式例題: QPMU{...} → 鍵の先頭 LEMO → LEMON）。鍵の長さ ≤ 既知平文の長さなら鍵そのものが出る
  - Beaufort（鍵 = 暗号文 + 平文）も同様に試す
  - Rail fence（2〜10 段）
"""
import argparse
import re
import string

U = string.ascii_uppercase


def shift(c, k, sign):
    if c.isupper():
        return U[(U.index(c) + sign * k) % 26]
    if c.islower():
        return U[(U.index(c.upper()) + sign * k) % 26].lower()
    return c


def vig(text, key, sign=-1, beaufort=False):
    out, i = [], 0
    for c in text:
        if c.isalpha():
            k = U.index(key[i % len(key)])
            if beaufort:
                base = U if c.isupper() else U.lower()
                out.append(base[(k - base.index(c)) % 26])
            else:
                out.append(shift(c, k, sign))
            i += 1
        else:
            out.append(c)
    return "".join(out)


def rail(text, n):
    pattern = list(range(n)) + list(range(n - 2, 0, -1))
    idx = sorted(range(len(text)), key=lambda i: (pattern[i % len(pattern)], i))
    out = [""] * len(text)
    for c, i in zip(text, idx):
        out[i] = c
    return "".join(out)


EN = [8.2, 1.5, 2.8, 4.3, 12.7, 2.2, 2.0, 6.1, 7.0, 0.15, 0.77, 4.0, 2.4, 6.7, 7.5, 1.9, 0.095, 6.0, 6.3, 9.1,
      2.8, 0.98, 2.4, 0.15, 2.0, 0.074]


def chi(text):
    n = len(text) or 1
    return sum((text.count(U[i]) - n * EN[i] / 100) ** 2 / (n * EN[i] / 100) for i in range(26))


def vigenere_auto(c, maxlen=20, top=4):
    """一致指数で周期候補を選び、列ごとにカイ二乗最小のずらし量で鍵を推定する（既知平文なしで解く）"""
    s = "".join(x for x in c.upper() if x in U)
    if len(s) < 20:
        return []
    def ic(t):
        n = len(t)
        return sum(t.count(ch) * (t.count(ch) - 1) for ch in U) / max(n * (n - 1), 1)
    per = sorted(range(1, min(maxlen, len(s) // 3) + 1),
                 key=lambda L: -sum(ic(s[i::L]) for i in range(L)) / L)[:top]
    out = []
    for L in sorted(per):
        key = ""
        for i in range(L):
            col = s[i::L]
            key += U[min(range(26), key=lambda k: chi("".join(U[(U.index(ch) - k) % 26] for ch in col)))]
        dec = lambda k: "".join(U[(U.index(ch) - U.index(k[i % L])) % 26] for i, ch in enumerate(s))
        # 短い暗号文では列ごとの推定が数文字ずれる（CRYPTO → CRIPTA）。辞書の同じ長さの単語で近いものを試して補正
        cands = [(-coverage(dec(key)), key, "")]
        for w in WORDS.get(L, ()):
            if sum(x != y for x, y in zip(w, key)) <= max(1, L // 2):
                cands.append((-coverage(dec(w)), w, "（辞書で補正）"))
        sc, k2, note = min(cands)
        out.append((L, k2 + note, dec(k2), sc))
    return out


def coverage(p):
    """平文のうち、辞書の英単語（4文字以上、貪欲に最長一致）で覆える割合。英文らしさの指標（大きいほど良い）"""
    i, hit, n = 0, 0, len(p)
    while i < n:
        for L in range(min(14, n - i), 3, -1):
            if p[i:i + L] in WORDS.get(L, ()):
                hit += L
                i += L
                break
        else:
            i += 1
    return hit / max(n, 1)


def _load_words(path="/usr/share/dict/words"):
    d = {}
    try:
        for w in open(path, encoding="utf-8", errors="ignore"):
            w = w.strip().upper()
            if w.isalpha() and w.isascii() and 3 <= len(w) <= 20:
                d.setdefault(len(w), set()).add(w)
    except FileNotFoundError:
        pass
    # 辞書に無いが CTF の鍵・平文によく出る語
    for w in ("CRYPTO CIPHER SECRET FLAG KEYWORD PASSWORD LEMON MONARCHY PLAYFAIR VIGENERE CAESAR ENIGMA DEFENSE "
              "DEFENCE CYBER CONTEST HACKER SECURITY JAPAN TOKYO ALPHA BRAVO CHARLIE DELTA ECHO FOXTROT "
              "CONGRATULATIONS SUCCESSFULLY DECODED ENCRYPTION DECRYPTION OUTER INNER WELLDONE").split():
        d.setdefault(len(w), set()).add(w)
    return d


WORDS = _load_words()


def playfair(text, key, decrypt=True):
    g = []
    for ch in (key.upper() + U).replace("J", "I"):
        if ch in U and ch not in g:
            g.append(ch)
    pos = {ch: divmod(i, 5) for i, ch in enumerate(g)}
    t = "".join(x for x in text.upper().replace("J", "I") if x in U)
    d = -1 if decrypt else 1
    out = ""
    for a, b in zip(t[0::2], t[1::2]):
        (r1, c1), (r2, c2) = pos[a], pos[b]
        if r1 == r2:
            out += g[r1 * 5 + (c1 + d) % 5] + g[r2 * 5 + (c2 + d) % 5]
        elif c1 == c2:
            out += g[((r1 + d) % 5) * 5 + c1] + g[((r2 + d) % 5) * 5 + c2]
        else:
            out += g[r1 * 5 + c2] + g[r2 * 5 + c1]
    return out


def chain(p, depth=0):
    """平文に「KEY IS X」があれば、その後ろを内側の暗号文とみなして X で Playfair / ヴィジュネル / Beaufort を試す
    （公式過去問「二重の格子」: 外側ヴィジュネル(CRYPTO) → KEY IS MONARCHY → 内側 Playfair）"""
    m = re.search(r"KEYIS", p)
    if not m or depth > 2:
        return
    tail = p[m.end():]
    keys = [tail[:n] for n in range(3, min(13, len(tail) - 8))]
    keys.sort(key=lambda k: (k not in WORDS.get(len(k), ()), -len(k)))  # 辞書にある長さを優先
    print(f"\n== 「KEY IS ...」を検出。鍵候補 {keys[:4]}… で残りを内側の暗号文として試す ==")
    res = []
    for k in keys:
        rest = tail[len(k):]
        for name, q in (("Playfair", playfair(rest[: len(rest) // 2 * 2], k)),
                        ("Vigenere", vig(rest, k)), ("Beaufort", vig(rest, k, beaufort=True))):
            res.append((-coverage(q), name, k, q))
    for sc, name, k, q in sorted(res)[:5]:
        print(f"  {name:8s} key={k:10s} 英単語率={-sc:4.0%}  {q}")
    print("  ※ 平文が大文字だけのとき、フラグは問題の形式例に合わせる（過去問の正解は flag{queenvictoria} と小文字）")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cipher")
    ap.add_argument("--prefix", default="FLAG")
    ap.add_argument("--words", default="/usr/share/dict/words")
    a = ap.parse_args()
    c, pre = a.cipher, a.prefix.upper()
    hit = re.compile(re.escape(pre) + r"\{", re.I)
    found = []

    def show(name, p):
        mark = "★" if hit.search(p) else " "
        if mark == "★":
            found.append((name, p))
        return f"{mark} {name:22s} {p}"

    lines = [show(f"ROT{k}", "".join(shift(x, k, 1) for x in c)) for k in range(26)]
    lines.append(show("ROT47", "".join(chr(33 + (ord(x) - 33 + 47) % 94) if 33 <= ord(x) <= 126 else x for x in c)))
    lines.append(show("Atbash", "".join(U[25 - U.index(x)] if x.isupper() else (U[25 - U.index(x.upper())].lower() if x.islower() else x) for x in c)))
    for n in range(2, 11):
        lines.append(show(f"rail{n}", rail(c, n)))

    letters = [x.upper() for x in c if x.isalpha()]
    if len(letters) >= len(pre):
        kp = "".join(U[(U.index(x) - U.index(p)) % 26] for x, p in zip(letters, pre))   # ヴィジュネル
        kb = "".join(U[(U.index(x) + U.index(p)) % 26] for x, p in zip(letters, pre))   # Beaufort
        lines.append(f"  ヴィジュネル鍵の先頭: {kp} / Beaufort 鍵の先頭: {kb}")
        cands = set()
        for L in range(1, len(pre) + 1):  # 鍵が既知平文より短い場合は周期で確定
            k = kp[:L]
            if all(kp[i] == k[i % L] for i in range(len(kp))):
                cands.add(("vig", k))
            k = kb[:L]
            if all(kb[i] == k[i % L] for i in range(len(kb))):
                cands.add(("beau", k))
        try:
            for w in open(a.words, encoding="utf-8", errors="ignore"):
                w = w.strip().upper()
                if w.isalpha() and len(w) >= len(pre):
                    if w.startswith(kp):
                        cands.add(("vig", w))
                    if w.startswith(kb):
                        cands.add(("beau", w))
        except FileNotFoundError:
            pass
        for kind, k in sorted(cands, key=lambda x: (len(x[1]), x)):
            p = vig(c, k, beaufort=(kind == "beau"))
            lines.append(show(f"{'Vigenere' if kind == 'vig' else 'Beaufort'} key={k}", p))
    if not found:
        # 既知平文が無い（フラグ形式が暗号文に出ていない）→ 頻度分析でヴィジュネルを解き、「KEY IS X」が出たら連鎖
        print("\n".join(l for l in lines if not l.startswith("  ")))
        print("\n== 頻度分析（ヴィジュネル。周期は一致指数の高い順）==")
        best = None
        for L, key, p, sc in vigenere_auto(c):
            print(f"  周期{L:2d} 鍵={key:18s} 英単語率={-sc:4.0%}  {p[:120]}")
            if best is None or sc < best[3]:
                best = (L, key, p, sc)
        if best:
            chain(best[2])
        return
    try:
        vocab = {w.strip().lower() for w in open(a.words, encoding="utf-8", errors="ignore") if len(w.strip()) > 1}
    except FileNotFoundError:
        vocab = set()
    vocab |= {"a", "i", "u"}
    leet = str.maketrans("013457@$", "oieastas")

    def score(p):  # FLAG{...} の中身を _ で区切り、leet を戻して英単語の割合を見る
        m = re.search(r"\{([^}]*)\}", p)
        toks = [t for t in re.split(r"[_\-\s]+", (m.group(1) if m else p).lower()) if t]
        alt = lambda t: {t.translate(leet), t.translate(str.maketrans("013457", "lieast"))}
        return sum(any(x in vocab for x in alt(t)) for t in toks) / max(len(toks), 1)

    found = sorted(set(found), key=lambda x: -score(x[1]))
    for name, p in found:
        print(f"★ {score(p):4.0%} {name:22s} {p}")
    print(f"\n候補 {len(found)} 件（英単語スコア順。leet を戻して英文として読めるものが正解のことが多い）")


if __name__ == "__main__":
    main()
