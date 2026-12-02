"""Independent, standard-library audit of released splits, selector, training order and estimands."""
import collections
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from study.io_utils import fingerprint, read, rows, sha


def mean(values):
    return statistics.fmean(values)


def ranked(values):
    return [1+sum(v>x for v in values)+(sum(v==x for v in values)-1)/2 for x in values]


def audit(out):
    lock=read(out/"protocol-lock.json")
    cfg=lock["config"]
    sel=read(out/"selection.json")
    assert lock["protocol"]==sha(ROOT/"PROTOCOL.md") and lock["upstream"]==sha(ROOT/"manifests/upstream.json")
    assert lock["config_digest"]==sel["config_digest"]==fingerprint(read(ROOT/"configs"/(cfg["id"]+".json")))
    assert lock["dependencies"]==sha(ROOT/"requirements.lock.txt")
    for name,h in lock["manifests"].items():
        assert sha(out/"manifests"/name)==h
    for name,h in sel["inputs"].items():
        assert sha(out/"calibration"/name)==h
    ids, vocab, combos=set(),set(),set()
    for split in ("cal_a","cal_b","dev","blind"):
        m=rows(out/"manifests"/(split+".jsonl"))
        keys={r["key"] for r in m}
        assert len(keys)==len(m) and keys.isdisjoint(vocab)
        vocab.update(keys)
        new={(r["template"],r["length"],r["distance"]) for r in m}
        assert new.isdisjoint(combos)
        combos.update(new)
        assert all(r["q"]-r["source"]==r["distance"] and r["distance"]>=cfg["window"] and
                   len(r["distractors"])==(3 if r["task"]=="multi" else 0) for r in m)
        assert ids.isdisjoint(r["id"] for r in m)
        ids.update(r["id"] for r in m)
    books=read(out/"manifests/books.json")
    bookids=[Path(r["object"]).stem for b in books.values() for r in b]
    assert len(bookids)==len(set(bookids))
    depth=len(next(iter(sel["layouts"].values()))["full"])
    data={}
    for era in ("early","mid"):
        for split in ("cal_a","cal_b"):
            part=rows(out/"calibration"/f"{era}-{split}.jsonl")
            ref={r["id"]:r["nll"] for r in part if r["layer"]==-1}
            manifest=rows(out/"manifests"/(split+".jsonl"))
            assert set(ref)=={r["id"] for r in manifest}
            assert len(part)==len(ref)*(depth+1)
            values=collections.defaultdict(list)
            for r in part:
                if r["layer"]>=0:
                    values[r["length"],r["band"],r["task"],r["layer"]].append(r["nll"]-ref[r["id"]])
            data[era,split]=values
    def rank(era,splits,n,b):
        return ranked([mean(mean(v for s in splits for v in data[era,s][n,b,t,l]) for t in ("single","multi"))
                       for l in range(depth)])
    def top(arrays):
        return sorted(sorted(range(depth),key=lambda i:(mean(v[i] for v in arrays),i))[:depth//4])
    bins=[(n,b) for n in cfg["lengths"] for b in ("lower","upper")]
    methods={"recent":top([rank("mid",["cal_a","cal_b"],n,b) for n,b in bins]),
             "early":top([rank("early",["cal_a","cal_b"],n,b) for n,b in bins])}
    for name,allowed in [("cross",("lower","upper")),("from_lower",("lower",)),("from_upper",("upper",))]:
        methods[name]=top([rank(era,["cal_a"],n,b) for n,b in bins if b in allowed for era in ("early","mid")])
    for layouts in sel["layouts"].values():
        assert all(layouts[k]==v for k,v in methods.items())
    completed=0
    summary=read(out/"tables/summary.json")
    blind={r["id"]:r for r in rows(out/"manifests/blind.jsonl")}
    windows={(r["id"],r["length"]):(r["start"],r["end"]) for r in rows(out/"manifests/test-excerpts.jsonl")}
    values={}
    for seed in cfg["seeds"]:
        stream=rows(out/"manifests"/f"train-{seed}.jsonl")
        for method,ls in sel["layouts"][str(seed)].items():
            arm=read(out/"arms"/(str(seed)+"-"+"-".join(map(str,ls))+".json"))
            assert arm["revision"]==lock["models"][1]
            assert [r["batch_sha256"] for r in arm["train"]]==[fingerprint(r["batch"]) for r in stream]
            assert all(math.isfinite(r["loss"]) and r["seconds"]>0 for r in arm["train"])
            result=arm["eval"][str(cfg["train_steps"])]
            assert len(result["retrieval"])==len(blind) and {r["id"] for r in result["retrieval"]}==set(blind)
            assert len(result["natural"])==len(windows)
            assert {(r["id"],r["length"]):(r["start"],r["end"]) for r in result["natural"]}==windows
            groups=collections.defaultdict(list)
            for r in result["retrieval"]:
                assert all(r[k]==blind[r["id"]][k] for k in ("target","task","band","length"))
                assert r["pred"]==max(range(4),key=lambda i:r["choice_logits"][i])
                assert r["correct"]==int(r["target"]==r["pred"])
                groups[r["length"],r["band"],r["task"]].append(r["correct"])
            assert all(len(x)==cfg["test_per_cell"] for x in groups.values())
            pg=[r for r in result["natural"] if r["corpus"]=="pg19"]
            assert {r["id"] for r in pg}=={b["object"] for b in books["test"]}
            values[seed,method]=(mean(map(mean,groups.values())),mean(r["nll"] for r in pg))
            completed+=1
    for r in summary["core"]:
        for i,k in [(0,"acc_"),(1,"nll_")]:
            val=mean(values[s,"cross"][i] for s in cfg["seeds"])
            base=mean(values[s,r["baseline"]][i] for s in cfg["seeds"])
            for key,num in (("method",val),("baseline",base),("diff",val-base)):
                assert math.isclose(r[k+key],num,abs_tol=1e-12)
    print(f"PASS {len(ids)} distinct synthetic items across splits, {len(bookids)} disjoint PG-19 books")
    print(f"PASS independent ranking reconstruction at both checkpoints, {depth} layers")
    print(f"PASS {completed} logical method/seed runs, identical paired token orders, all final contrasts")


if __name__=="__main__":
    audit(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"evidence/pilot")
