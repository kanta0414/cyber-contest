# 既知平文 "flag" から4バイト鍵を復元
import pathlib
c = pathlib.Path(__file__).with_name("files").joinpath("enc.bin").read_bytes()
key = bytes(a ^ b for a, b in zip(c, b"flag"))
print(bytes(x ^ key[i % 4] for i, x in enumerate(c)).decode())
