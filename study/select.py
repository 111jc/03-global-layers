"""Calibration is an offline stage. This module only requests the two calibration splits."""
import argparse
from collections import defaultdict
from pathlib import Path
import random

import numpy as np
from .data import make_items
from .io_utils import fingerprint, jsonl, models, read, rows, save, sha
from .model import Hybrid, batches, now, resources, setup


def calibrate(cfg, out, era, device):
    setup(cfg, device=device)
    meta = models(cfg)[{"early": 0, "mid": 1}[era]]
    t = now(device)
    model = Hybrid(meta, cfg["window"], device)
    load_seconds = now(device)-t
    all_layers = set(range(model.depth))
    costs = {}
    for split in ("cal_a", "cal_b"):
        items = make_items(cfg, split)
        scored = []
        t = now(device)
        calls = 0
        for layer in [-1, *range(model.depth)]:
            model.globals = all_layers - {layer}
            for batch in batches(items, cfg["eval_batch"]):
                vals = model.retrieve(batch)
                calls += 1
                scored.extend(dict(id=r["id"], length=r["length"], band=r["band"], task=r["task"],
                                   layer=layer, nll=r["nll"]) for r in vals)
        elapsed = now(device)-t
        costs[split] = dict(seconds=elapsed, example_forwards=len(scored), batched_calls=calls,
                            input_tokens=sum(r["length"] for r in scored))
        jsonl(out / f"{era}-{split}.jsonl", scored)
    save(out / f"{era}-cost.json", dict(model=meta, load_seconds=load_seconds, costs=costs, resources=resources(device)))


def ranks(scores):
    a = np.asarray(scores)
    # Midranks (one is best), with no noise or pre-rounded scores.
    return np.array([1 + np.count_nonzero(a > x) + (np.count_nonzero(a == x)-1)/2 for x in a])


def delta_arrays(records, depth):
    by_item = defaultdict(dict)
    for r in records:
        by_item[(r["length"], r["band"], r["task"], r["id"])][r["layer"]] = r["nll"]
    cells = defaultdict(list)
    for (length,band,task,ident), score in sorted(by_item.items()):
        assert set(score) == {-1, *range(depth)}
        cells[(length,band,task)].append((ident,[score[layer]-score[-1] for layer in range(depth)]))
    return cells


def select(cfg, cal, dest):
    data, cub, per = {}, {}, {}
    paths = {}
    for era in ("early","mid"):
        for split in ("cal_a","cal_b"):
            key = era + "-" + split
            path = cal / (key + ".jsonl")
            rec = rows(path)
            paths[path.name] = sha(path)
            depth = max(r["layer"] for r in rec) + 1
            data[key] = delta_arrays(rec, depth)
            cub[key] = {c:np.array([x[1] for x in a]) for c,a in data[key].items()}
    for c in data["early-cal_a"]:
        assert [r[0] for r in data["early-cal_a"][c]] == [r[0] for r in data["mid-cal_a"][c]]
        assert set(r[0] for r in data["mid-cal_a"][c]).isdisjoint(r[0] for r in data["mid-cal_b"][c])
    assert depth % 4 == 0
    bins = sorted({(n,b) for n,b,t in cub["early-cal_a"]})
    for key, cells in cub.items():
        per[key] = {c:np.mean([cells[(*c,t)].mean(axis=0) for t in ("single","multi")],axis=0) for c in bins}
    k = depth//4

    def choose(rank_matrix):
        scores = np.mean(rank_matrix, axis=0)
        return sorted(sorted(range(depth), key=lambda i:(scores[i],i))[:k])

    combined = {b:(ranks(per["early-cal_a"][b])+ranks(per["mid-cal_a"][b]))/2 for b in bins}
    layouts = {"cross": choose(list(combined.values()))}
    for method,era in (("recent","mid"),("early","early")):
        layouts[method] = choose([ranks((per[era+"-cal_a"][b]+per[era+"-cal_b"][b])/2) for b in bins])
    layouts["periodic"] = list(range(3,depth,4))
    layouts["ends"] = list(range((k+1)//2)) + list(range(depth-k//2,depth))
    for band in ("lower","upper"):
        layouts[f"from_{band}"] = choose([v for (_,b),v in combined.items() if b == band])
    layouts["full"] = list(range(depth))
    correlations = []
    rng = np.random.default_rng(3107)
    for b in bins:
        for first,second in [("early-cal_a","mid-cal_a"),("mid-cal_a","mid-cal_b")]:
            a,z = per[first][b], per[second][b]
            def rho(u,v):
                r1,r2 = ranks(u),ranks(v)
                return float(np.corrcoef(r1,r2)[0,1]) if r1.std() and r2.std() else None
            sims = []
            paired = first.startswith("early")
            for _ in range(1000):
                u,v = [],[]
                for typ in ("single","multi"):
                    x,y = cub[first][(*b,typ)],cub[second][(*b,typ)]
                    idx = rng.integers(len(x),size=len(x))
                    jdx = idx if paired else rng.integers(len(y),size=len(y))
                    u.append(x[idx].mean(0))
                    v.append(y[jdx].mean(0))
                s = rho(np.mean(u,0),np.mean(v,0))
                if s is not None:
                    sims.append(s)
            correlations.append(dict(length=b[0],band=b[1],first=first,second=second,rho=rho(a,z),
                                     ci=np.quantile(sims,[.025,.975]).tolist() if sims else None,
                                     top_k_overlap=len(set(choose([ranks(a)])) & set(choose([ranks(z)]))),k=k))
    by_seed = {}
    for seed in cfg["seeds"]:
        random_layers = sorted(random.Random(seed).sample(range(depth),k))
        by_seed[str(seed)] = {**layouts, "random": random_layers}
        assert all(len(set(ls)) == (depth if key == "full" else k) and all(0 <= i < depth for i in ls)
                   for key,ls in by_seed[str(seed)].items())
    scoretable = [dict(sweep=key,length=n,band=b,layer=i,delta=float(arr[i]),rank=float(ranks(arr)[i]))
                  for key,m in per.items() for (n,b),arr in m.items() for i in range(depth)]
    return save(dest,dict(inputs=paths,config_digest=fingerprint(cfg),layouts=by_seed,correlations=correlations,scores=scoretable))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("config")
    p.add_argument("cal",type=Path)
    p.add_argument("stage", choices=["early","mid","seal"])
    p.add_argument("--device",default="cpu")
    a = p.parse_args()
    cfg = read(a.config)
    if a.stage == "seal":
        select(cfg,a.cal,a.cal.parent/"selection.json")
    else:
        calibrate(cfg,a.cal,a.stage,a.device)
