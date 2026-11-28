# PNG の IEND 以降に連結された ZIP を取り出す
import io, zipfile, pathlib
d = pathlib.Path(__file__).with_name("files").joinpath("image.png").read_bytes()
z = zipfile.ZipFile(io.BytesIO(d[d.index(b"PK\x03\x04"):]))
for name in z.namelist(): print(name, z.read(name).decode())
