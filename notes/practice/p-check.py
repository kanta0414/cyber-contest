# check.pyc（Python 3.12）: 条件は c ^ K ^ i == E[i] → c = E[i] ^ K ^ i
# 注意: pyc は作成した Python のバージョンで読む（marshal 形式はバージョン依存）
import marshal, pathlib
code = marshal.loads(pathlib.Path(__file__).with_name("files").joinpath("check.pyc").read_bytes()[16:])
E, K = code.co_consts[0], code.co_consts[1]
print(bytes(e ^ K ^ i for i, e in enumerate(E)).decode())
