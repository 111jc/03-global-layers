"""Check IEEEtran artifacts, cross-edition numbering and embedded fonts, then render all pages."""
import hashlib
import json
import re
import subprocess
import unicodedata
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT/"paper/ieee"
BUILD = ROOT/".cache/ieee-build"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def normalized(value):
    return "".join(unicodedata.normalize("NFKC", value).split()).replace("−", "-")


def fonts_from(page):
    found = set()
    fonts = page["/Resources"].get("/Font")
    for font in fonts.get_object().values() if fonts is not None else []:
        data = font.get_object()
        descendants = data.get("/DescendantFonts", [font])
        for child in descendants:
            descriptor = child.get_object().get("/FontDescriptor")
            if descriptor is None:
                assert data["/Subtype"] == "/Type3", str(data.get("/BaseFont"))
            else:
                assert any(k in descriptor.get_object() for k in ("/FontFile","/FontFile2","/FontFile3")), str(data["/BaseFont"])
        found.add(str(data.get("/BaseFont")).split("+")[-1])
    return found


def check():
    keys = {}
    fonts = {}
    info = {}
    bibliography = {}
    for lang in ("en","zh"):
        target = PAPER/f"{lang}.pdf"
        reader = PdfReader(target)
        assert reader.metadata.author == ("梁家聪" if lang == "zh" else "Jiacong Liang")
        assert len(reader.pages) in (3,4)
        pages = []
        all_text = []
        fonts[lang] = set()
        for p in reader.pages:
            assert float(p.mediabox.width) == 612 and float(p.mediabox.height) == 792
            text = normalized(p.extract_text())
            assert len(text) > 260 and "\ufffd" not in text
            all_text.append(text)
            names = fonts_from(p)
            assert names
            fonts[lang].update(names)
            pages.append({"paper_size_pt":[612,792], "normalized_characters":len(text), "embedded_fonts":sorted(names)})
        joined = "".join(all_text)
        title = "用早期检查点选择全局注意力层" if lang == "zh" else "ChoosingGlobalAttentionLayers"
        assert title in joined
        values = ("71.53", "52.78", "+18.75", "6.25,31.94", "+0.0923", "0.0365,0.1605",
                  "36.11", "28.13", "+7.99", "1.38,14.58", "48/48", "106,496", "3.5372", "3.4449")
        assert all(number in joined for number in values), [(lang,n) for n in values if n not in joined]
        aux = (BUILD/lang/f"{lang}.aux").read_text(encoding="utf-8")
        keys[lang] = dict(re.findall(r"\\newlabel\{([^}]+)\}\{\{([^}]+)",aux))
        bibliography[lang] = (BUILD/lang/f"{lang}.bbl").read_bytes()
        out = BUILD/"images"/lang
        out.mkdir(exist_ok=True,parents=True)
        subprocess.run(["pdftoppm","-r","120","-png",str(target),str(out/"final")],check=True)
        info[lang] = {"pdf_sha256":digest(target),"pages":pages,"matched_values":list(values)}
    assert keys["en"]==keys["zh"] and len(keys["en"])==8, keys
    assert bibliography["en"]==bibliography["zh"]
    assert any("SimSun" in name or "Fandol" in name or "Noto" in name for name in fonts["zh"]), fonts
    info["common_labels"]=keys["en"]
    info["matching_bibliography"]=True
    path=ROOT/"evidence/final-review/pdf-check.json"
    path.write_text(json.dumps(info,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
    print("PASS both IEEEtran PDFs: matched metrics, equation/table/figure labels and bibliography")
    print("PASS letter pages with embedded fonts, all pages rendered for inspection")


if __name__=="__main__":
    check()
