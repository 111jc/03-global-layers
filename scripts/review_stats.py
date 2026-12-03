"""Verify the key shortcut and compute the family-paired supplementary statistics."""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from study.io_utils import fingerprint, read, rows, save


def shortcut(cfg):
    from study.data import make_items,tokenizer
    tok=tokenizer(cfg)
    result=[]
    for r in make_items(cfg,"blind"):
        # Read record colors before the suffix query. Do not read the query or gold when predicting.
        template_prefix=r["template"].split(" <key>")[0]
        pre=tok.decode(r["ids"][:-1])
        last_query=pre.rfind("\n"+template_prefix+" ")
        assert last_query>=0
        prefix=pre[:last_query]
        colors=("red","blue","green","gold")
        matches=re.findall(r"\n"+re.escape(template_prefix)+r" ash pilot (?:[bcdfghjkmnprstvz] ){4}([bcdfghjkmnprstvz]) (?:=|:) (red|blue|green|gold)",prefix)
        choices=[v for letter,v in matches if letter in "bgms"]
        assert len(matches)==(1 if r["task"]=="single" else 4) and len(choices)==1
        guess=colors.index(choices[0])
        result.append(dict(id=r["id"],task=r["task"],record_count=len(matches),prediction=guess,
                           target=r["target"],correct=int(guess==r["target"])))
    return result


def calculate(src):
    import numpy as np
    observations={}
    for method in ("cross","recent"):
        per_seed=[]
        for s in (17,41,73):
            raw=rows(src/f"rotation-{s}-{method}.jsonl")
            assert len(raw)==96 and all(r["correct"]==(r["target"]==r["pred"]) for r in raw)
            groups=[]
            for f in range(24):
                fam=sorted((r for r in raw if r["family"]==f),key=lambda r:r["slot"])
                assert len(fam)==4 and len({r["prefix_sha256"] for r in fam})==1
                assert {r["target"] for r in fam}==set(range(4))
                assert [r["distance"] for r in fam]==[134,156,390,412]
                groups.append(fam)
            per_seed.append(groups)
        observations[method]=per_seed
    def pack(method,field):
        return np.array([[[r[field] for r in family] for family in seed] for seed in observations[method]])
    for field in ("id","input_sha256","prefix_sha256","target"):
        assert np.array_equal(pack("cross",field),pack("recent",field))
    ids=pack("cross","input_sha256")
    for i in (1,2):
        assert np.array_equal(ids[0],ids[i])
    rng=np.random.default_rng(22003)
    si=rng.integers(3,size=(5000,3,1))
    fi=rng.integers(24,size=(5000,1,24))
    x,y=(pack(m,"correct").mean(axis=2) for m in ("cross","recent"))
    diff=x-y
    ci=np.quantile(diff[si,fi].mean(axis=(1,2)),[.025,.975]).tolist()
    methods={}
    for m,z in (("cross",x),("recent",y)):
        pred=pack(m,"pred")
        methods[m]=dict(accuracy=float(z.mean()),per_seed=z.mean(axis=1).tolist(),
                        at_least_two_predictions=float(np.mean([len(set(f))>1 for seed in pred for f in seed])),
                        all_four_correct=float((z==1).mean()))
    return dict(families=24,queries=96,seeds=[17,41,73],methods=methods,
                diff=float(diff.mean()),ci=ci,per_seed_diff=diff.mean(axis=1).tolist(),
                last_value_baseline=0.25,bootstrap_draws=5000,bootstrap_seed=22003)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--raw",type=Path,default=ROOT/"evidence/final-review")
    p.add_argument("--shortcut",action="store_true")
    a=p.parse_args()
    if a.shortcut:
        from study.io_utils import jsonl
        data=shortcut(read(ROOT/"configs/pilot.json"))
        jsonl(a.raw/"shortcut.jsonl",data)
        print("Prefix-only key-suffix rule:",sum(r["correct"] for r in data),"/",len(data))
    else:
        result=calculate(a.raw)
        save(a.raw/"rotation-summary.json",result)
        print(json.dumps(result))
