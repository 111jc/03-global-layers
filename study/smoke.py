"""Development-only tests, including a mask that makes distant retrieval impossible."""
import argparse
from collections import Counter
import time
import torch
from .data import Corpus, make_items
from .io_utils import models, read, save
from .model import Hybrid, batches, local_mask, now, resources, setup


def check(cfg, device):
    setup(cfg, device=device)
    rows = make_items(cfg, "dev")
    model = Hybrid(models(cfg)[1], cfg["window"], device)
    one = rows[0]
    ids = model.tensor([one["ids"]])
    sep = one["source"]
    altered = ids.clone()
    altered[0, sep] = one["candidates"][(one["target"] + 1) % 4]
    report = {"model": models(cfg)[1]["revision"], "mask_cases": 0}
    for n in [0,1,2,7,64,65]:
        for w in [0,1,2,5,64,65,70]:
            mask = local_mask(n,w,model.device)[0,0].cpu().tolist()
            assert all(row == [k <= q and q-k < w for k in range(n)] and sum(row) == min(w, q+1)
                       for q,row in enumerate(mask))
            report["mask_cases"] += 1
    with torch.inference_mode():
        dense = model.hidden(ids)
        z = model.net.embed_out(dense[:, -2])
        ref = model.net(input_ids=ids, use_cache=False, logits_to_keep=2).logits[:,0]
        report["native_logit_max_abs"] = (z-ref).abs().max().item()
        assert torch.allclose(z,ref,atol=3e-4,rtol=1e-5)
        model.globals = set()
        model.width = ids.shape[1]
        report["wide_mask_max_abs"] = (model.hidden(ids)-dense).abs().max().item()
        assert report["wide_mask_max_abs"] < 3e-4
        model.width = 1
        report["unit_window_remote_effect"] = (model.hidden(ids)[:,-2] - model.hidden(altered)[:,-2]).abs().max().item()
        assert report["unit_window_remote_effect"] == 0
        model.globals = set(range(model.depth))
        report["dense_remote_effect"] = (dense[:,-2] - model.hidden(altered)[:,-2]).abs().max().item()
        assert report["dense_remote_effect"] > 1e-5
        future = ids.clone()
        future[0,-1] = altered[0,sep]
        report["future_effect"] = (model.hidden(future)[:,:-1] - dense[:,:-1]).abs().max().item()
        assert report["future_effect"] <= 1e-6
    for name, gl in [("full",set(range(model.depth))),("periodic",set(range(3,model.depth,4)))]:
        model.globals, model.width = gl, cfg["window"]
        start = now(device)
        outcome = [v for batch in batches(rows,cfg["eval_batch"]) for v in model.retrieve(batch)]
        report[name] = {"items": outcome, "seconds": now(device)-start,
                        "accuracy": sum(r["correct"] for r in outcome)/len(outcome)}
    report["resources"] = resources(device)
    report["pg_validation"] = model.natural(Corpus(cfg).excerpts("validation")[:1], cfg["tail"])
    return report


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("config")
    p.add_argument("output")
    p.add_argument("--device", default="cpu")
    a=p.parse_args()
    result=check(read(a.config), a.device)
    save(a.output, result)
    print({k:v for k,v in result.items() if k not in ("full","periodic","resources","pg_validation")})
    print({k:(result[k]["accuracy"],result[k]["seconds"]) for k in ("full","periodic")})
