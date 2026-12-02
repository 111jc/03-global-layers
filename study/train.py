"""Train one frozen layout and one seed in a fresh process. Blind scores never drive training."""
import argparse
from pathlib import Path
import torch
from .data import Corpus, item_manifest, make_items
from .io_utils import ROOT, fingerprint, jsonl, models, read, rows, save, sha
from .model import Hybrid, batches, now, resources, setup
from .transfer import wiki_excerpts


def evaluate(model, items, passages, cfg, include, device):
    model.net.eval()
    t = now(device)
    ret = [row for batch in batches(items,cfg["eval_batch"]) for row in model.retrieve(batch)]
    nat = [row for batch in batches(passages,cfg["eval_batch"]) for row in model.natural(batch,cfg["tail"])]
    elapsed = now(device)-t
    return {"retrieval":ret, "natural":nat, "seconds":elapsed,
            "input_tokens":sum(r["length"] for r in [*ret,*nat])}


def train(cfg, out, seed, layers, names, device):
    lock = read(out/"protocol-lock.json")
    sel = read(out/"selection.json")
    assert lock["config_digest"] == sel["config_digest"] == fingerprint(cfg)
    assert lock["protocol"] == sha(ROOT/"PROTOCOL.md")
    for key,expected in sel["inputs"].items():
        assert sha(out/"calibration"/key) == expected
    assert sorted(k for k,v in sel["layouts"][str(seed)].items() if v == layers) == sorted(names)
    for key,expected in lock["manifests"].items():
        assert sha(out/"manifests"/key) == expected
    setup(cfg,seed,device)
    mid = models(cfg)[1]
    model = Hybrid(mid,cfg["window"],device)
    model.globals = set(layers)
    opt = torch.optim.AdamW(model.net.parameters(),lr=cfg["lr"],betas=(.9,.95),eps=1e-8,
                            weight_decay=.1,foreach=False)
    corpus = Corpus(cfg)
    items = make_items(cfg,"blind")
    assert item_manifest(items) == rows(out/"manifests/blind.jsonl")
    passages = corpus.excerpts("test") + wiki_excerpts(cfg,corpus.tokenizer)
    assert [{**{k:v for k,v in ex.items() if k != "ids"},"tokens_sha256":fingerprint(ex["ids"])} for ex in passages] == rows(out/"manifests/test-excerpts.jsonl")
    order = rows(out/"manifests"/f"train-{seed}.jsonl")
    assert len(order) == cfg["train_steps"]
    marks = cfg["eval_steps"] if {"cross","recent","periodic"}.intersection(names) else [0,cfg["train_steps"]]
    key = "-".join(map(str,layers))
    init_path = out/"initial"/(key+".json")
    # Alias only within this run, device and sealed selection.
    if not init_path.exists():
        result = evaluate(model,items,passages,cfg,0,device)
        save(init_path,dict(selection=sha(out/"selection.json"),device=device,metrics=result))
    init = read(init_path)
    assert init["selection"] == sha(out/"selection.json") and init["device"] == device
    logs = []
    evals = {}
    for rec in order:
        step = rec["step"]
        batch = corpus.materialize(rec["batch"])
        assert [fingerprint(v) for v in batch] == [r["tokens_sha256"] for r in rec["batch"]]
        model.net.train()
        t = now(device)
        loss, norm = model.step(batch,opt)
        elapsed = now(device)-t
        logs.append(dict(step=step,loss=loss,grad_norm=norm,seconds=elapsed,input_tokens=sum(map(len,batch)),
                         labels=sum(len(v)-1 for v in batch),batch_sha256=fingerprint(rec["batch"])))
        if step in marks:
            evals[str(step)] = evaluate(model,items,passages,cfg,step,device)
    save(out/"arms"/f"{seed}-{key}.json",dict(seed=seed,layers=layers,methods=names,initial=init_path.relative_to(out).as_posix(),
                                             initial_sha256=sha(init_path),selection_sha256=sha(out/"selection.json"),
                                             revision=mid["revision"],train=logs,eval=evals,resources=resources(device)))


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("config")
    p.add_argument("out",type=Path)
    p.add_argument("seed",type=int)
    p.add_argument("methods",nargs="+")
    p.add_argument("--device",default="cpu")
    a=p.parse_args()
    layouts = read(a.out/"selection.json")["layouts"][str(a.seed)]
    train(read(a.config),a.out,a.seed,layouts[a.methods[0]],a.methods,a.device)
