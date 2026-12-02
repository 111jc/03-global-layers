"""Optional second natural material, grouped by article before tokenization."""
import hashlib
import re
from .fetch import download
from .io_utils import CACHE, ROOT, read


def wiki_excerpts(cfg, tokenizer):
    if cfg.get("transfer_text") is None:
        return []
    import pyarrow.parquet as pq
    assert cfg["transfer_text"] == "wikitext-2-raw-v1"
    spec = read(ROOT / "manifests/wikitext.json")
    path = CACHE / "wikitext" / "test.parquet"
    url = f"https://huggingface.co/datasets/{spec['repo']}/resolve/{spec['revision']}/{spec['file']}"
    download((path,[url],spec))
    lines = pq.read_table(path, columns=["text"])["text"].to_pylist()
    documents, body, title = [], [], None
    for line in lines:
        heading = re.fullmatch(r"\s*=\s*([^=].*?)\s*=\s*", line)
        if heading and not line.strip().startswith(("==", "= =")):
            if title:
                documents.append((title,"".join(body)))
            title, body = heading.group(1).strip(), [line]
        elif title:
            body.append(line)
    if title:
        documents.append((title,"".join(body)))
    result = []
    for idx,(title, text) in enumerate(documents):
        ids = tokenizer.encode(text,add_special_tokens=False).ids
        end = 3*len(ids)//4
        if end < max(cfg["lengths"]):
            continue
        ident = f"wiki/{idx}/" + hashlib.sha256(title.encode()).hexdigest()[:16]
        for length in cfg["lengths"]:
            result.append(dict(id=ident, length=length, start=end-length, end=end,
                               ids=ids[end-length:end], corpus="wikitext"))
    assert result
    return result
