"""Create an upstream manifest. Normal reproduction reads the committed lock instead."""
import base64
import concurrent.futures
import hashlib
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def get_json(url):
    for attempt in range(6):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "global-layers-research/1"})
            with urllib.request.urlopen(request, timeout=30) as stream:
                return json.load(stream)
        except OSError:
            if attempt == 5:
                raise
            time.sleep(attempt + 1)


def model(spec):
    size, step = spec
    repo = f"EleutherAI/pythia-{size}"
    info = get_json(f"https://huggingface.co/api/models/{repo}/revision/step{step}?blobs=true")
    files = {f["rfilename"]: f for f in info["siblings"]}
    weight = "model.safetensors" if "model.safetensors" in files else "pytorch_model.bin"
    chosen = {}
    for name in ["config.json", "tokenizer.json", weight]:
        f = files[name]
        chosen[name] = {k: f[k] for k in ("size", "blobId")}
        if "lfs" in f:
            chosen[name]["sha256"] = f["lfs"]["sha256"]
    return {"repo": repo, "step": step, "revision": info["sha"], "weights": weight, "files": chosen}


def books(split):
    # Server's lexicographic prefix sample is fixed in the released manifest.
    query = urllib.parse.urlencode({"prefix": split + "/", "maxResults": 512,
                                    "fields": "items(name,size,generation,md5Hash)"})
    info = get_json("https://storage.googleapis.com/storage/v1/b/deepmind-gutenberg/o?" + query)
    records = [f for f in info["items"] if f["name"].endswith(".txt") and 60000 <= int(f["size"]) <= 2000000]
    records.sort(key=lambda f: hashlib.sha256(("research03/" + f["name"]).encode()).hexdigest())
    return split, [{"object": f["name"], "generation": f["generation"], "size": int(f["size"]),
                    "md5": base64.b64decode(f["md5Hash"]).hex()} for f in records[:80]]


if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        models = list(pool.map(model, [(s, t) for s in ("160m", "410m") for t in (16000, 72000)]))
        pg = dict(pool.map(books, ["train", "validation", "test"]))
    assert len({Path(b["object"]).stem for split in pg.values() for b in split}) == sum(map(len, pg.values()))
    folder = ROOT / "manifests"
    folder.mkdir(exist_ok=True)
    (folder / "upstream.json").write_text(json.dumps({"models": models, "pg19": pg}, indent=2) + "\n", encoding="utf-8")
    print([(m["repo"], m["step"], m["revision"], m["weights"]) for m in models])
    print({k: len(v) for k, v in pg.items()})
