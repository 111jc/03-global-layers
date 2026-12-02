"""Check the delivered paper and render every page for visual review (pypdf, Pillow, Poppler)."""
import hashlib
import json
import re
import subprocess
import unicodedata
from pathlib import Path
from PIL import Image,ImageOps
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
pdf=ROOT/"paper/global-layers.pdf"
cache=ROOT/".cache/paper-render/pages"
cache.mkdir(parents=True,exist_ok=True)
reader=PdfReader(str(pdf))
titles=["用早期检查点选择全局注意力层","逐层干预与等预算选择","末次更新的预注册对照",
        "哪些层的名次在两个时点保持一致","布局对照与实际运行成本","复现方法"]
assert len(reader.pages)==len(titles)
checks=[]
for i,(page,title) in enumerate(zip(reader.pages,titles),1):
    t="".join(unicodedata.normalize("NFKC",page.extract_text()).split())
    assert title in t and f"{i}/6" in t and "{{" not in t, (i,title,t[:120],t[-120:])
    sz=[round(float(page.mediabox.width),1),round(float(page.mediabox.height),1)]
    assert 590<sz[0]<600 and 837<sz[1]<846
    checks.append({"page":i,"heading":title,"size_pt":sz,"extracted_nonspace_chars":len(t)})
subprocess.run(["pdftoppm","-r","125","-png",str(pdf),str(cache/"page")],check=True)
sheet=Image.new("RGB",(1080,1024),"#d8dedc")
for i in range(6):
    p=cache/f"page-{i+1}.png"
    with Image.open(p).convert("RGB") as im:
        checks[i]["render_size_px"]=list(im.size)
        thumb=ImageOps.contain(im,(348,498))
        sheet.paste(thumb,(6+(i%3)*360,6+(i//3)*512))
sheet.save(cache/"contact.png")
with pdf.open("rb") as stream:
    digest=hashlib.file_digest(stream,"sha256").hexdigest()
target=ROOT/"evidence/paper-check.json"
target.write_text(json.dumps({"pdf_sha256":digest,"pages":checks},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print("PASS six A4 pages, Chinese headings, page numbers, complete Poppler rendering")
