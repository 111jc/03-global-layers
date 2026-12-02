"""Rebuild paired statistics and CSV tables from frozen arm logs. No model is loaded."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
import numpy as np
from .io_utils import fingerprint, read, rows, save, sha

ORDER = ["cross","recent","periodic","ends","random","early","from_lower","from_upper","full"]


def csvfile(path, records):
    with path.open("w",encoding="utf-8",newline="") as f:
        w = csv.DictWriter(f,fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)


def collect(out,cfg,sel):
    obs,arms = {}, {}
    for seed in cfg["seeds"]:
        order = rows(out/"manifests"/f"train-{seed}.jsonl")
        want = [fingerprint(r["batch"]) for r in order]
        for name,layers in sel["layouts"][str(seed)].items():
            key = "-".join(map(str,layers))
            run = read(out/"arms"/f"{seed}-{key}.json")
            assert run["selection_sha256"] == sha(out/"selection.json") and run["revision"] == read(out/"protocol-lock.json")["models"][1]
            assert name in run["methods"] and run["seed"] == seed and run["layers"] == layers
            assert [r["batch_sha256"] for r in run["train"]] == want
            assert [r["step"] for r in run["train"]] == list(range(1,cfg["train_steps"]+1))
            assert sha(out/run["initial"]) == run["initial_sha256"]
            zero = read(out/run["initial"])["metrics"]
            arms[seed,name] = run
            for step,ev in [(0,zero),*((int(k),v) for k,v in run["eval"].items())]:
                obs[seed,name,step] = ev
                assert len(ev["retrieval"]) == 4 * len(cfg["lengths"]) * cfg["test_per_cell"]
                assert len([r for r in ev["natural"] if r["corpus"]=="pg19"]) == cfg["books"]["test"]*len(cfg["lengths"])
    return obs,arms


def matrix(obs,seeds,name,step,what="correct",corpus="pg19"):
    parts = defaultdict(list)
    for seed in seeds:
        ev = obs[seed,name,step]
        data = defaultdict(dict)
        if what=="nll":
            per_book = defaultdict(list)
            for r in ev["natural"]:
                if r["corpus"] == corpus:
                    per_book[r["id"]].append(r["nll"])
            data[corpus] = {book:np.mean(v) for book,v in per_book.items()}
        else:
            for r in ev["retrieval"]:
                data[r["length"],r["band"],r["task"]][r["id"]] = r[what]
        for k,m in data.items():
            ids = sorted(m)
            parts[k].append((ids,[m[i] for i in ids]))
    assert all(all(x[0]==v[0][0] for x in v) for v in parts.values())
    return {k:(v[0][0],np.asarray([x[1] for x in v],dtype=float)) for k,v in parts.items()}


def contrast(a,b,B):
    # Crossed item/seed uncertainty. Seed replicates share the same sampled item IDs.
    rng = np.random.default_rng(91231)
    assert a.keys()==b.keys()
    s=next(iter(a.values()))[1].shape[0]
    si=rng.integers(s,size=(B,s,1))
    draws=np.zeros(B)
    total_a,total_b,disagree=0.,0.,0.
    for k in sorted(a):
        assert a[k][0]==b[k][0]
        x,y=a[k][1],b[k][1]
        n=x.shape[1]
        indices=rng.integers(n,size=(B,1,n))
        d=x-y
        draws += d[si,indices].mean((1,2))/len(a)
        total_a += x.mean()/len(a)
        total_b += y.mean()/len(a)
        disagree += (d!=0).mean()/len(a)
    lo,hi=np.quantile(draws,[.025,.975]).tolist()
    return dict(method=float(total_a),baseline=float(total_b),diff=float(total_a-total_b),
                rel_pct=float(100*(total_a-total_b)/total_b) if total_b else None,
                lo=lo,hi=hi,nonidentical_fraction=float(disagree))


def prefixed(prefix,d):
    return {prefix+k:v for k,v in d.items()}


def main(out):
    lock=read(out/"protocol-lock.json")
    cfg=lock["config"]
    sel=read(out/"selection.json")
    obs,arms=collect(out,cfg,sel)
    tables=out/"tables"
    tables.mkdir(exist_ok=True)
    final=cfg["train_steps"]
    seeds=cfg["seeds"]
    B=cfg["bootstrap"]
    mats={}
    def get(name,step,metric="correct",corpus="pg19"):
        k=(name,step,metric,corpus)
        if k not in mats:
            mats[k]=matrix(obs,seeds,name,step,metric,corpus)
        return mats[k]
    def both(method,base,step):
        return dict(method=method,baseline=base,step=step,
                    **prefixed("acc_",contrast(get(method,step),get(base,step),B)),
                    **prefixed("nll_",contrast(get(method,step,"nll"),get(base,step,"nll"),B)))
    core=[both("cross",name,final) for name in ORDER if name!="cross"]
    traj=[both("cross",base,step) for base in ("recent","periodic") for step in cfg["eval_steps"]]
    cells=[]
    by_band=[]
    for name in ORDER:
        x,y=get(name,final),get("recent",final)
        for k in sorted(x):
            n,band,task=k
            cells.append(dict(method=name,baseline="recent",length=n,band=band,task=task,
                              **prefixed("acc_",contrast({k:x[k]},{k:y[k]},B))))
        for n,band in sorted({(n,b) for n,b,t in x}):
            pred=lambda k:k[0]==n and k[1]==band
            by_band.append(dict(method=name,baseline="recent",length=n,band=band,
                                **prefixed("acc_",contrast({k:v for k,v in x.items() if pred(k)},
                                                          {k:v for k,v in y.items() if pred(k)},B))))
    individual=[]
    for name in ORDER:
        for i,seed in enumerate(seeds):
            def avg(k):
                return float(np.mean([z[1][i].mean() for z in get(name,final,k).values()]))
            run=arms[seed,name]
            individual.append(dict(method=name,seed=seed,layers=" ".join(map(str,run["layers"])),
                                   acc=avg("correct"),free_acc=avg("free_correct"),nll=avg("nll"),
                                   train_seconds=sum(r["seconds"] for r in run["train"]),
                                   peak_rss_bytes=run["resources"]["peak_process_rss_bytes"]))
    cal={era:read(out/"calibration"/f"{era}-cost.json") for era in ("early","mid")}
    sweeps={"cross":[("early","cal_a"),("mid","cal_a")],"recent":[("mid","cal_a"),("mid","cal_b")],
            "early":[("early","cal_a"),("early","cal_b")]}
    costs=[]
    for name in ORDER:
        # Report the full shared two-sweep measurement for the one-band ablations.
        use=sweeps.get("cross" if name.startswith("from_") else name,[])
        totals={k:sum(cal[e]["costs"][p][k] for e,p in use) for k in ("seconds","input_tokens","example_forwards","batched_calls")}
        load_s=sum(cal[e]["load_seconds"] for e in set(e for e,p in use))
        logs=[arms[s,name] for s in seeds]
        sec=sum(r["seconds"] for l in logs for r in l["train"])
        nt=sum(r["input_tokens"] for l in logs for r in l["train"])
        g=[l["resources"]["peak_cuda_allocated_bytes"] for l in logs]
        reserves=[l["resources"]["peak_cuda_reserved_bytes"] for l in logs]
        costs.append(dict(method=name,cal_seconds=totals["seconds"],cal_load_seconds=load_s,
                          cal_tokens=totals["input_tokens"],example_forwards=totals["example_forwards"],
                          batched_calls=totals["batched_calls"],train_inputs_per_seed=nt//len(seeds),
                          train_seconds_per_seed=sec/len(seeds),train_tokens_per_s=nt/sec,
                          eval_tokens_per_s=sum(l["eval"][str(final)]["input_tokens"] for l in logs)/
                                            sum(l["eval"][str(final)]["seconds"] for l in logs),
                          peak_rss_mib=max(l["resources"]["peak_process_rss_bytes"] for l in logs)/2**20,
                          peak_gpu_alloc_mib=max(g)/2**20 if g[0] is not None else None,
                          peak_gpu_reserved_mib=max(reserves)/2**20 if reserves[0] is not None else None))
    assert costs[0]["cal_tokens"]==costs[1]["cal_tokens"] and costs[0]["example_forwards"]==costs[1]["example_forwards"]
    status={}
    for t in traj:
        t["criterion"] = ("meaningful_gain" if t["acc_lo"]>.05 and t["nll_hi"]<=.05 else
                          "degradation" if t["acc_hi"]<-.05 or t["nll_lo"]>.05 else
                          "equivalence" if cfg["id"]!="pilot" and t["acc_lo"]>=-.05 and t["acc_hi"]<=.05 and t["nll_hi"]<=.05
                          else "insufficient")
    for base in ("recent","periodic"):
        seq=[r for r in traj if r["baseline"]==base]
        status[base]={"final":seq[-1]["criterion"],"catch_up_step":next((r["step"] for i,r in enumerate(seq)
                      if any(v["criterion"]=="meaningful_gain" for v in seq[:i]) and
                      all(v["criterion"]=="equivalence" for v in seq[i:])),None)}
    quality=[dict(method=n,corpus="wikitext",**prefixed("nll_",contrast(get(n,final,"nll","wikitext"),get("recent",final,"nll","wikitext"),B)))
             for n in ORDER] if cfg.get("transfer_text") else []
    # Descriptive, post-registration controls. All distractors have distinct, incorrect values.
    calibration_items=rows(out/"manifests/cal_a.jsonl")+rows(out/"manifests/cal_b.jsonl")
    fixed=max(range(4),key=lambda i:sum(r["target"]==i for r in calibration_items))
    blind_groups=defaultdict(list)
    for r in rows(out/"manifests/blind.jsonl"):
        blind_groups[r["length"],r["band"],r["task"]].append(r)
    task_controls=[]
    for (n,b,t),group in sorted(blind_groups.items()):
        last=sum(r["source"]==max([r["source"],*r["distractors"]]) for r in group)
        task_controls.append(dict(length=n,band=b,task=t,n_items=len(group),last_value_acc=last/len(group),
                                  calibration_majority_index=fixed,
                                  fixed_color_acc=sum(r["target"]==fixed for r in group)/len(group),
                                  gold_histogram=[sum(r["target"]==i for r in group) for i in range(4)]))
    outputs={"core":core,"trajectory":traj,"by_cell":cells,"by_band":by_band,"seeds":individual,"costs":costs,
             "task_controls":task_controls,
             "rank_correlations":[{**r,"ci_lo":r["ci"][0],"ci_hi":r["ci"][1]} for r in sel["correlations"]]}
    if quality:
        outputs["transfer_nll"]=quality
    for name,tab in outputs.items():
        csvfile(tables/(name+".csv"),tab)
    save(tables/"summary.json",dict(profile=cfg["id"],status=status,core=core,trajectory=traj,costs=costs,
                                   seeds=individual,by_band=by_band,ranks=sel["correlations"],secondary_corpus=quality,
                                   task_controls=task_controls))
    print(f"Verified {len(list((out/'arms').glob('*.json')))} physical seed/layout runs. Tables: {tables}")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    main(p.parse_args().out)
