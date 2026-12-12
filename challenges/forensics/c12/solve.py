# コメントが付いた段落の隠し文字(vanish)にある Base64 の内部呼称コードを復号する
import base64, os, re, zipfile
x = zipfile.ZipFile(os.path.join(os.path.dirname(__file__), "files/training_report.docx")).read("word/document.xml").decode()
code = re.search(r"内部呼称コードは([A-Za-z0-9+/=]+)", x).group(1)
print("FLAG{%s}" % base64.b64decode(code).decode())
