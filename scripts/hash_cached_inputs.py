"""Hash downloaded model and PG-19 bytes without including those materials in the release."""
import argparse
import csv
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from study.io_utils import CACHE, model_dir, models, read, sha


def write(out):
    cfg=read(out/"protocol-lock.json")["config"]
    sources=[]
    for meta in models(cfg):
        for name in meta["files"]:
            path=model_dir(meta)/name
            sources.append((meta["repo"]+"/"+name,meta["revision"],path))
    for split in read(out/"manifests/books.json").values():
        for book in split:
            sources.append(("pg19/"+book["object"],book["generation"],CACHE/"pg19"/book["object"]))
    with (out/"input-sha256.csv").open("w",encoding="utf-8",newline="") as stream:
        w=csv.writer(stream)
        w.writerow(["source","revision_or_generation","bytes","sha256"])
        for name,rev,path in sources:
            w.writerow([name,rev,path.stat().st_size,sha(path)])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    write(p.parse_args().out)
