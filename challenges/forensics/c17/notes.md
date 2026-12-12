## main
- 静的解析のみ。状態は毎秒「ビット置換+XOR」のアフィン写像。上限時刻まで2分累乗で早送りして復号 (solve.py)
- FLAG{predictable_state_breaks_the_key} 確信度: 高
- 静的リンクELF/PE。ミッション時計(DAT_9008,64bit)が -1 に達するとだけ走る復号処理。
  鍵列ループ: key_{n+1} = bitpermute64(key_n) ^ 0x3d61108f81f034e3 (GF(2)アフィン写像)。初期 key=seed=0x1e30cbb2d857f90b、
  実行回数 M=(2^64-1)-init_clock(init=0x054a2fb1)。アフィン写像のM乗を2進べき乗で計算→ key=0x7e32aacd8b4db88f。
  その key を種に splitmix64 2系統(golden gamma + 定数 0xd1b54a32d192ed03, rotl29)を XOR した鍵列で 212B 暗号文(DAT_a440)を復号。
  → 日本語の乗っ取り指令＋ FLAG{predictable_state_breaks_the_key}。solve.py で完全再現。確信度: 高
