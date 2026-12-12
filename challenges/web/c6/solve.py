import base64, json, re, zipfile
js = zipfile.ZipFile("files/site.zip").read("site/assets/app.min.js").decode()
m = json.loads(base64.b64decode(re.search(r"sourceMappingURL=data:[^,]*base64,([A-Za-z0-9+/=]+)", js).group(1)))
for name, src in zip(m["sources"], m["sourcesContent"]):
    for line in src.splitlines():
        if "FLAG{" in line:
            print(name, "|", line.strip())
