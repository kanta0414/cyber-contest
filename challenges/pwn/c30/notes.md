
## S4 (12:50)
- read_unlock_code(0x4019be): 引数を定数 0x4d6e74436f6465 と比較し、一致時に FLAG_CT を復号して write
- 復号は splitmix64 ストリーム暗号。シード = その定数。鍵がバイナリに即値で入っている（タイトル「合言葉は、見えている」）
- → 実行不要。FLAG_CT(0x480020, 0x24B) を solve.py でオフライン復号
- FLAG{un5e4l3d_f1r3_c0ntr0l_b7a92e4c}（36文字=0x24、長さ一致）
