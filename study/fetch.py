"""Fetch versioned public files and validate against the committed upstream lock."""
import concurrent.futures
import hashlib
import os
import shutil
import time
import urllib.parse
import urllib.request
from pathlib import Path
from .io_utils import CACHE, UPSTREAM, model_dir, models, read, save, sha


def verify(path, spec):
    if not path.is_file() or path.stat().st_size != spec["size"]:
        return False
    if "sha256" in spec:
        return sha(path) == spec["sha256"]
    if "md5" in spec:
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "md5").hexdigest() == spec["md5"]
    h = hashlib.sha1(f"blob {spec['size']}\0".encode() + path.read_bytes())
    return h.hexdigest() == spec["blobId"]


def download(job):
    path, urls, spec = job
    path.parent.mkdir(parents=True, exist_ok=True)
    if verify(path, spec):
        return
    tmp = path.with_suffix(path.suffix + ".part")
    for attempt in range(8):
        try:
            url = urls[attempt % len(urls)]
            req = urllib.request.Request(url, headers={"User-Agent": "global-layers-research/1"})
            with urllib.request.urlopen(req, timeout=90) as source, tmp.open("wb") as dest:
                shutil.copyfileobj(source, dest, length=1024 * 1024)
            if not verify(tmp, spec):
                raise OSError(f"Digest/size mismatch for {path.name}")
            os.replace(tmp, path)
            print(f"Verified {path.name} ({spec['size']:,} bytes)", flush=True)
            return
        except (OSError, EOFError) as exc:
            print(f"Retry {path.name}: {type(exc).__name__} {str(exc)[:90]}", flush=True)
            if attempt == 7:
                raise
            time.sleep(min(12, 1 + 2 * attempt))


def fetch(cfg):
    jobs = []
    for model in models(cfg):
        for name, spec in model["files"].items():
            suffix = f"/{model['repo']}/resolve/{model['revision']}/{name}?download=true"
            jobs.append((model_dir(model) / name, [host + suffix for host in ("https://huggingface.co", "https://hf-mirror.com")], spec))
    selected = {}
    for split, count in cfg["books"].items():
        offset = cfg.get("book_offsets", {}).get(split, 0)
        wanted = read(UPSTREAM)["pg19"][split][offset:offset + count]
        assert len(wanted) == count
        selected[split] = wanted
        for spec in wanted:
            name = spec["object"]
            url = "https://storage.googleapis.com/deepmind-gutenberg/" + name + "?generation=" + spec["generation"]
            jobs.append((CACHE / "pg19" / name, [url], spec))
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        list(pool.map(download, jobs))
    return selected


if __name__ == "__main__":
    import sys
    fetch(read(sys.argv[1]))
