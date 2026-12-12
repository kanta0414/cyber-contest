## sub-misc
- 構成: 条件付き拡散 UNet(64x64)。torch/onnxruntime は無いので numpy で再実装 (solve.py)。
- class_emb が 11x128 (数字は10種類のはず) -> ラベル 10 が隠しクラス。まず生成して確認する。
- ラベル10 (seed 0-5) はすべて文字画像 "h1d / d3n" = h1dd3n (work/class10.png)。形式は英小文字数字+"_"1つなので残り半分がある。
- 0-9 の seed0-7 (web版RNG, work/alld.png) は普通の数字。残りはまれな出力の可能性 -> digit 7 を大量サンプル (work/search.py)。
- digit 7 を seed 0-959 (20step) 生成 -> 約3% (32/960) が文字画像 "_c1 / s" (work/rare_avg.png)。seed 32 は 50step でも出る。
- solve.py で両方を再現 (work/solve.png): "h1d d3n" + "_c1 s" -> FLAG{h1dd3n_c1s} (h1dd3n_cls = hidden class)。形式 (英小文字数字, "_"1つ) と一致。
- 2行目は1文字だけで中央寄せ、x ハイトの小文字 s (5 ではない)。他の digit のまれな出力は未調査。
