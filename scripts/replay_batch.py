"""Replay the first frozen blind batch at update zero from the real middle checkpoint."""
import argparse
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from study.data import make_items
from study.io_utils import models, read, save
from study.model import Hybrid, batches, setup


def replay(out,device):
    cfg=read(out/"protocol-lock.json")["config"]
    chosen=read(out/"selection.json")["layouts"][str(cfg["seeds"][0])]
    meta=models(cfg)[1]
    setup(cfg,device=device)
    model=Hybrid(meta,cfg["window"],device)
    batch=next(batches(make_items(cfg,"blind"),cfg["eval_batch"]))
    checks={}
    for name in ("cross","recent"):
        layers=chosen[name]
        model.globals=set(layers)
        expected=read(out/"initial"/("-".join(map(str,layers))+".json"))
        assert expected["device"]==device
        saved={r["id"]:r for r in expected["metrics"]["retrieval"]}
        actual=model.retrieve(batch)
        max_logit=max(abs(a-b) for row in actual for a,b in zip(row["choice_logits"],saved[row["id"]]["choice_logits"]))
        max_nll=max(abs(r["nll"]-saved[r["id"]]["nll"]) for r in actual)
        assert all(r["pred"]==saved[r["id"]]["pred"] for r in actual)
        assert max(max_logit,max_nll)<3e-4
        checks[name]={"layout":layers,"max_abs_choice_logit":max_logit,"max_abs_nll":max_nll,"all_predictions_match":True}
    return {"model_revision":meta["revision"],"step":0,"device":device,"items":[r["id"] for r in batch],"checks":checks}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("dest",type=Path)
    p.add_argument("--device",default="cpu")
    a=p.parse_args()
    result=replay(a.out,a.device)
    save(a.dest,result)
    print(result["checks"])
