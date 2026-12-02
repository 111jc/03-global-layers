"""Validate the planned transfer inputs without loading weights or making test predictions."""
import concurrent.futures
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from study.data import book_plan, make_items, tokenizer
from study.fetch import download
from study.io_utils import model_dir, models, read, save
from study.transfer import wiki_excerpts


def check():
    pilot=read(ROOT/"configs/pilot.json")
    formal=read(ROOT/"configs/formal.json")
    cfg=read(ROOT/"configs/transfer.json")
    jobs=[]
    for meta in models(cfg):
        for name in ("config.json","tokenizer.json"):
            urls=[f"{host}/{meta['repo']}/resolve/{meta['revision']}/{name}?download=true"
                  for host in ("https://huggingface.co","https://hf-mirror.com")]
            jobs.append((model_dir(meta)/name,urls,meta["files"][name]))
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        list(pool.map(download,jobs))
    checkpoint=read(model_dir(models(cfg)[1])/"config.json")
    tok=tokenizer(cfg)
    wiki=wiki_excerpts(cfg,tok)
    assert max(cfg["lengths"])<=checkpoint["max_position_embeddings"]
    assert checkpoint["num_hidden_layers"] % 4 == 0
    test_books=lambda c:{b["object"] for b in book_plan(c)["test"]}
    assert test_books(pilot).isdisjoint(test_books(formal)) and test_books(formal)==test_books(cfg)
    plan={}
    for c in (formal,cfg):
        dev=make_items(c,"dev")
        assert {r["length"] for r in dev}==set(c["lengths"])
        plan[c["id"]]={"dev_inputs_checked":len(dev),"planned_blind_items":len(c["lengths"])*4*c["test_per_cell"],
                       "planned_train_tokens_per_seed_layout":sum(c["batch"]*c["lengths"][i%len(c["lengths"])] for i in range(c["train_steps"])),
                       "new_pg19_books":len(test_books(c))}
    return dict(models=[m["revision"] for m in models(cfg)],layers=checkpoint["num_hidden_layers"],
                max_context=checkpoint["max_position_embeddings"],wiki_articles=len({r["id"] for r in wiki}),
                wiki_windows_by_length={str(n):sum(r["length"]==n for r in wiki) for n in cfg["lengths"]},
                plans=plan,empirical_transfer_metrics=False)


if __name__=="__main__":
    target=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"runs/transfer-inputs.json"
    result=check()
    save(target,result)
    print(result)
