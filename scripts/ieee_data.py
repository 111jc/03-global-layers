"""Generate language-neutral typesetting values, table rows and figure data from audited logs."""
import csv
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT/"evidence/pilot/tables"
EXTRA = ROOT/"evidence/final-review"
DEST = ROOT/"paper/ieee/generated"

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def csv_rows(path):
    with path.open(encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f))

def row(cells):
    return " & ".join(map(str,cells))+r" \\"

def fmt(x,p=2,sign=False):
    if abs(x)<.5*10**-p:
        x=0
    rounded=Decimal(str(x)).quantize(Decimal(1).scaleb(-p),rounding=ROUND_HALF_UP)
    return format(rounded,("+" if sign else "")+f".{p}f")

def ci(a,b,k=1,p=2):
    return r"\pairCI{"+fmt(a*k,p)+"}{"+fmt(b*k,p)+"}"

def write(name,content):
    DEST.mkdir(parents=True,exist_ok=True)
    (DEST/name).write_text(content.rstrip()+"\n",encoding="utf-8",newline="\n")

def write_rows(name, macro, rows):
    write(name+".tex", r"\newcommand{\%s}{%%"%macro+"\n"+"\n".join(rows)+"%\n}")

def generate():
    data=read_json(TABLES/"summary.json")
    sup=read_json(EXTRA/"rotation-summary.json")
    sel=read_json(ROOT/"evidence/pilot/selection.json")
    smoke=read_json(ROOT/"evidence/pilot/smoke.json")
    q={r["baseline"]:r for r in data["core"]}
    c=q["recent"]
    costs={r["method"]:r for r in data["costs"]}
    seeds=data["seeds"]
    per={(r["method"],r["seed"]):r for r in seeds}
    x,y=costs["cross"],costs["recent"]
    labels={"cross":r"\bi{双时点}{Two times}","recent":r"\bi{仅中期}{Middle only}",
            "periodic":r"\bi{等距}{Periodic}","ends":r"\bi{首尾}{Ends}",
            "random":r"\bi{随机}{Random}","full":r"\bi{全开}{Full}",
            "from_lower":r"\bi{仅较近档}{Lower only}"}
    macros={"AccX":fmt(100*c["acc_method"]),"AccM":fmt(100*c["acc_baseline"]),"AccDiff":fmt(100*c["acc_diff"],2,True),
            "AccCI":ci(c["acc_lo"],c["acc_hi"],100),"AccRel":fmt(c["acc_rel_pct"],2,True),
            "NllX":fmt(c["nll_method"],4),"NllM":fmt(c["nll_baseline"],4),"NllDiff":fmt(c["nll_diff"],4,True),
            "NllCI":ci(c["nll_lo"],c["nll_hi"],1,4),"NllRel":fmt(c["nll_rel_pct"],2,True),
            "CalX":fmt(x["cal_seconds"]),"CalM":fmt(y["cal_seconds"]),"CalForwards":x["example_forwards"],
            "CalBatches":x["batched_calls"],"CalTokens":f"{x['cal_tokens']:,}",
            "MemX":fmt(x["peak_rss_mib"]/1024),"MemM":fmt(y["peak_rss_mib"]/1024),
            "TrainX":fmt(x["train_tokens_per_s"],1),"TrainM":fmt(y["train_tokens_per_s"],1),
            "OpenAcc":fmt(100*mean(v["free_acc"] for v in seeds if v["method"]=="cross")),
            "RotX":fmt(100*sup["methods"]["cross"]["accuracy"]),"RotM":fmt(100*sup["methods"]["recent"]["accuracy"]),
            "RotDiff":fmt(100*sup["diff"],2,True),"RotCI":ci(*sup["ci"],100),
            "SwitchX":fmt(100*sup["methods"]["cross"]["at_least_two_predictions"],1),
            "SwitchM":fmt(100*sup["methods"]["recent"]["at_least_two_predictions"],1),
            "ControlCount":sum(r["correct"] for r in map(json.loads,(EXTRA/"shortcut.jsonl").read_text().splitlines())),
            "MaskTests":smoke["mask_cases"],"MaskRemote":fmt(smoke["dense_remote_effect"],3),
            "TrainBooksUsed":len({r["book"] for s in (17,41,73) for line in (ROOT/f"evidence/pilot/manifests/train-{s}.jsonl").read_text().splitlines() for r in json.loads(line)["batch"]})}
    a=next(r for r in data["ranks"] if r["first"]=="early-cal_a" and r["band"]=="lower")
    b=next(r for r in data["ranks"] if r["first"]=="early-cal_a" and r["band"]=="upper")
    macros.update(RhoL=fmt(a["rho"],3),RhoU=fmt(b["rho"],3),RhoLCI=ci(*a["ci"],p=3),RhoUCI=ci(*b["ci"],p=3))
    write("numbers.tex","\n".join(r"\newcommand{\%s}{%s}"%(k,v) for k,v in macros.items()))
    primary=[]
    for method in ("recent","periodic"):
        cr=q[method]
        for typ,unit,mult,prec in (("acc_",r"\bi{检索}{Retrieval} (\%)",100,2),("nll_","NLL",1,4)):
            primary.append(row([labels[method],unit,fmt(cr[typ+"baseline"]*mult,prec),fmt(cr[typ+"method"]*mult,prec),
                                fmt(cr[typ+"diff"]*mult,prec,True),fmt(cr[typ+"rel_pct"],2,True)+r"\%",
                                ci(cr[typ+"lo"],cr[typ+"hi"],mult,prec),fmt(costs[method]["cal_seconds"],1)+" / "+fmt(x["cal_seconds"],1)]))
    write_rows("primary","PrimaryRows",primary)
    layout_rows=[]
    for name,label in labels.items():
        rowdata=[v for v in seeds if v["method"]==name]
        layout=rowdata[0]["layers"].replace(" ",",")
        if name=="full": layout="0--11"
        if name=="random": layout=r"\bi{随种子}{per seed}"
        layout_rows.append(row([label,layout,fmt(100*mean(v["acc"] for v in rowdata)),fmt(mean(v["nll"] for v in rowdata),4),
                                fmt(costs[name]["train_tokens_per_s"],1),fmt(costs[name]["peak_rss_mib"]/1024)]))
    write_rows("layouts","LayoutRows",layout_rows)
    seed_rows=[]
    for i,s in enumerate(sup["seeds"]):
        xp=per["cross",s]
        yp=per["recent",s]
        seed_rows.append(row([s,fmt(yp["acc"]*100),fmt(xp["acc"]*100),fmt(yp["nll"],4),fmt(xp["nll"],4),
                              fmt(sup["methods"]["recent"]["per_seed"][i]*100),fmt(sup["methods"]["cross"]["per_seed"][i]*100)]))
    write_rows("seeds","SeedRows",seed_rows)
    trace=[]
    for r in data["trajectory"]:
        if r["baseline"]=="recent":
            trace.append(row([r["step"],fmt(r["acc_diff"]*100,2,True),ci(r["acc_lo"],r["acc_hi"],100),
                              fmt(r["nll_diff"],4,True)]))
    write_rows("trajectory","TrajectoryRows",trace)
    heat=[]
    for band,name in (("lower","L"),("upper","U")):
        for era,step in (("early","16k"),("mid","72k")):
            ranks=sorted((r for r in sel["scores"] if r["band"]==band and r["sweep"]==era+"-cal_a"),key=lambda r:r["layer"])
            heat.append(row([name+"/"+step,*[r"\rankcell{"+str(int(r["rank"]))+"}" for r in ranks]]))
            assert all(float(r["rank"]).is_integer() for r in ranks)
    write_rows("rankmap","RankRows",heat)
    bands=[]
    for name,which in (("cross","lower"),("cross","upper"),("from_lower","upper"),("from_upper","lower")):
        r=next(r for r in data["by_band"] if r["method"]==name and r["band"]==which)
        lbl=labels.get(name,r"\bi{仅较远档}{Upper only}")
        bands.append(row([lbl,"L" if which=="lower" else "U",fmt(100*r["acc_diff"],2,True),ci(r["acc_lo"],r["acc_hi"],100)]))
    write_rows("bands","BandRows",bands)
    write("values.json",json.dumps(dict(numbers=macros,inputs=["evidence/pilot/tables/summary.json","evidence/pilot/selection.json","evidence/final-review/rotation-summary.json"]),indent=2,ensure_ascii=False))
    print(f"Shared IEEE tables and figure data regenerated in {DEST.name}/")
if __name__=="__main__":
    generate()
