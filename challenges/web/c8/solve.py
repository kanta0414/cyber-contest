# /api/puzzles/<id> が solution を返すので、特別招待面(id=3)を描画して読む
import requests
from PIL import Image
p = requests.get("http://web-02.ctfd.contest/api/puzzles/3", timeout=10).json()
w, h, s = p["width"], p["height"], p["solution"]
img = Image.new("L", (w, h), 255)
img.putdata([0 if v else 255 for v in s])
img.resize((w * 14, h * 14), Image.NEAREST).save("work/board3.png")
for y in range(h):
    print("".join("#" if s[y * w + x] else "." for x in range(w)))
