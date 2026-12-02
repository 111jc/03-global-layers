"""Seal split membership, source digests and the exact per-seed training order."""
import argparse
from pathlib import Path
from .data import Corpus, FORMATS, OFFSETS, item_manifest, make_items
from .io_utils import ROOT, UPSTREAM, fingerprint, jsonl, models, read, save, sha
from .transfer import wiki_excerpts


def prepare(cfg, out):
    assert cfg["steps_pre"] == [16000,72000] and cfg["lengths"] == sorted(set(cfg["lengths"]))
    assert all(8*cfg["window"] <= n <= 2048 for n in cfg["lengths"])
    assert cfg["eval_steps"][0] == 0 and cfg["eval_steps"][-1] == cfg["train_steps"]
    assert len(set(cfg["seeds"])) == len(cfg["seeds"])
    mdir = out / "manifests"
    all_keys, all_surfaces, all_offsets = set(), set(), set()
    for part in ("dev","cal_a","cal_b","blind"):
        records = make_items(cfg,part)
        keys = {r["key"] for r in records}
        assert len(keys) == len(records) and keys.isdisjoint(all_keys)
        assert set(FORMATS[part]).isdisjoint(all_surfaces) and set(OFFSETS[part]).isdisjoint(all_offsets)
        all_keys.update(keys)
        all_surfaces.update(FORMATS[part])
        all_offsets.update(OFFSETS[part])
        jsonl(mdir / (part+".jsonl"),item_manifest(records))
    corpus = Corpus(cfg)
    save(mdir / "books.json",corpus.plan)
    for split in ("validation","test"):
        examples = corpus.excerpts(split)
        if split == "test":
            examples += wiki_excerpts(cfg, corpus.tokenizer)
        jsonl(mdir / (split+"-excerpts.jsonl"),[{**{k:v for k,v in ex.items() if k != "ids"},
                                                  "tokens_sha256":fingerprint(ex["ids"])} for ex in examples])
    for seed in cfg["seeds"]:
        jsonl(mdir / f"train-{seed}.jsonl",corpus.training(seed))
    manifest = {p.name:sha(p) for p in sorted(mdir.iterdir()) if p.is_file()}
    save(out/"protocol-lock.json",dict(config=cfg,config_digest=fingerprint(cfg),protocol=sha(ROOT/"PROTOCOL.md"),
                                      upstream=sha(UPSTREAM),dependencies=sha(ROOT/"requirements.lock.txt"),
                                      models=[m["revision"] for m in models(cfg)],manifests=manifest))


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("config")
    p.add_argument("out",type=Path)
    a=p.parse_args()
    prepare(read(a.config),a.out)
