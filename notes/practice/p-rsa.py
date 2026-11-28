# e=3 かつ m^3 < n なら c の整数立方根が m
import gmpy2, re, pathlib
t = pathlib.Path(__file__).with_name("files").joinpath("output.txt").read_text()
n, e, c = (int(re.search(rf"{k} = (\d+)", t).group(1)) for k in "nec")
for k in range(10000):  # m^3 = c + k*n も一応探索
    m, exact = gmpy2.iroot(c + k * n, e)
    if exact:
        print(int(m).to_bytes((int(m).bit_length() + 7) // 8, "big").decode()); break
