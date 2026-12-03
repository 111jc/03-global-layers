"""Replay the original train function and score a pre-specified fixed-prefix query rotation."""
import argparse
import json
import sys
from pathlib import Path

def balanced(cfg):
    from study.data import COLORS, FILLER, key_string, seeded, tokenizer
    from study.io_utils import fingerprint
    tok = tokenizer(cfg)
    enc = lambda text: tok.encode(text, add_special_tokens=False).ids
    colors = [enc(c)[0] for c in COLORS]
    filler = [enc(s) for s in FILLER]
    assert all(len(enc(c)) == 1 for c in COLORS)
    result = []
    for family in range(24):
        rng = seeded(f"review03/rotation/v1/{family}")
        q = 510
        order = list(range(4))
        vals = list(range(4))
        rng.shuffle(order)
        rng.shuffle(vals)
        cues = [enc("\nLedger cedar " + key_string(4*(911+family*137)+k) + " :") for k in order]
        assert len({len(c) for c in cues}) == 1
        prefix = []
        while len(prefix) < 512:
            prefix.extend(rng.choice(filler))
        prefix = prefix[:512]
        used = set()
        for j,distance in enumerate([134,156,390,412]):
            pos = q-distance
            ix = set(range(pos-len(cues[j]),pos+1))
            assert ix.isdisjoint(used)
            used.update(ix)
            prefix[pos-len(cues[j]):pos+1] = cues[j]+[colors[vals[j]]]
        cut = q+1-len(cues[0])
        shared = fingerprint(prefix[:cut])
        for j,distance in enumerate([134,156,390,412]):
            tokens = prefix[:cut]+cues[j]+[colors[vals[j]]]
            assert len(tokens)==512 and tokens[q-distance]==tokens[-1]
            result.append(dict(id=f"review/{family}/{j}",family=family,slot=j,
                               prefix_sha256=shared,input_sha256=fingerprint(tokens),
                               length=512,band="lower" if j<2 else "upper",task="rotation",
                               distance=distance,target=vals[j],candidates=colors,ids=tokens))
    return result


def projection(run):
    ev=lambda z: {k:z[k] for k in ("retrieval","natural","input_tokens")}
    return dict(revision=run["revision"],seed=run["seed"],layers=run["layers"],
                train=[{k:v for k,v in r.items() if k!="seconds"} for r in run["train"]],
                evaluation={k:ev(v) for k,v in run["eval"].items()})


def replay(src,out,seed,method,evidence):
    sys.path.insert(0,str(src))
    from study import train
    from study.io_utils import fingerprint, jsonl, read, save, sha
    from study.model import batches
    cfg=read(src/"configs/pilot.json")
    frozen=read(out/"selection.json")
    archived=src/"evidence/pilot"
    assert frozen==read(archived/"selection.json")
    layouts=frozen["layouts"][str(seed)]
    layers=layouts[method]
    aliases=[k for k,v in layouts.items() if v==layers]
    original_evaluate=train.evaluate
    def evaluate(model,items,books,cfg,step,device):
        result=original_evaluate(model,items,books,cfg,step,device)
        if step==cfg["train_steps"]:
            items=balanced(cfg)
            raw=[]
            for batch in batches(items,cfg["eval_batch"]):
                for item,pred in zip(batch,model.retrieve(batch),strict=True):
                    raw.append({**{k:item[k] for k in ("family","slot","prefix_sha256","input_sha256","distance")},**pred})
            jsonl(evidence/f"rotation-{seed}-{method}.jsonl",raw)
        return result
    train.evaluate=evaluate
    try:
        train.train(cfg,out,seed,layers,aliases,"cpu")
    finally:
        train.evaluate=original_evaluate
    name=f"{seed}-"+"-".join(map(str,layers))+".json"
    old=read(archived/"arms"/name)
    new=read(out/"arms"/name)
    p,q=projection(old),projection(new)
    digests=[fingerprint(p),fingerprint(q)]
    oldzero=read(archived/old["initial"])["metrics"]
    newzero=read(out/new["initial"])["metrics"]
    zero_equal=all(oldzero[k]==newzero[k] for k in ("natural","retrieval","input_tokens"))
    entry=dict(seed=seed,method=method,aliases=aliases,layout=layers,
               scientific_sha256_original=digests[0],scientific_sha256_replay=digests[1],
               exact_scientific_replay=p==q,initial_scores_exact=zero_equal,
               raw_original_sha256=sha(archived/"arms"/name),
               compared_steps=list(new["eval"]),calibration_files=frozen["inputs"])
    save(evidence/f"replay-{seed}-{method}.json",entry)
    if p!=q or not zero_equal:
        raise ValueError("Scientific results differ; investigate before release")
    print(seed,method,"exact replay",digests[1],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--seed",type=int,choices=(17,41,73),required=True)
    p.add_argument("--method",choices=("cross","recent"),required=True)
    a=p.parse_args()
    replay(a.source.resolve(),a.out.resolve(),a.seed,a.method,a.evidence.resolve())
