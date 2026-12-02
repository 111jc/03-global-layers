"""Populate the pilot manuscript from verified tables and optionally print the same HTML."""
import argparse
import csv
import html
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from statistics import mean

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"evidence/pilot"
PAPER=ROOT/"paper"
NAMES={"cross":"双时点","recent":"最近时点","periodic":"等距","ends":"首尾","random":"随机",
       "early":"只看早期","from_lower":"仅较近档选层","from_upper":"仅较远档选层","full":"全开"}
def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))
def number(v,p=2,signed=False):
    if abs(v)<.5*10**(-p):
        v=0.
    out=format(v,("+" if signed else "")+f".{p}f")
    return out.replace("-","−")
def pct(v):
    return number(100*v)+"%"
def intr(lo,hi,p=2):
    return "["+number(lo,p)+", "+number(hi,p)+"]"
def interval(row,k,fac=1,p=2):
    return intr(row[k+"lo"]*fac,row[k+"hi"]*fac,p)
def table(head,arr):
    line=lambda kind,values:"<tr>"+"".join(f"<{kind}>{html.escape(str(v))}</{kind}>" for v in values)+"</tr>"
    return '<table class="numeric tight dense"><thead>'+line("th",head)+"</thead><tbody>"+"".join(line("td",r) for r in arr)+"</tbody></table>"


def render():
    d=read(OUT/"tables/summary.json")
    sm=read(OUT/"smoke.json")
    lock=read(OUT/"protocol-lock.json")
    assert d["profile"]=="pilot"
    comp={r["baseline"]:r for r in d["core"]}
    costs={r["method"]:r for r in d["costs"]}
    c=comp["recent"]
    u,z=costs["cross"],costs["recent"]
    seed=lambda name,s:next(r for r in d["seeds"] if r["seed"]==s and r["method"]==name)
    byband=lambda name,band:next(r for r in d["by_band"] if r["method"]==name and r["band"]==band)
    rank=lambda band:next(r for r in d["ranks"] if r["band"]==band and r["first"]=="early-cal_a")
    with (OUT/"tables/by_cell.csv").open(encoding="utf-8") as f:
        cells=list(csv.DictReader(f))
    task=lambda t,b:pct(float(next(r["acc_method"] for r in cells if r["method"]=="cross" and r["task"]==t and r["band"]==b)))
    tag=d["status"]["recent"]["final"]
    decisions={"insufficient":"这次小试证据不足，尚不能确认加入早期检查点达到预注册的检索优势。",
               "meaningful_gain":"在此小试条件下，双时点法越过了预注册的检索优势和自然质量门槛。",
               "degradation":"在此小试条件下，双时点法触及预注册的退化判据。"}
    dec=decisions[tag]
    if tag=="insufficient" and c["acc_lo"]>.05:
        dec="检索差的区间下界超过预注册的 +5 个百分点。自然质量门槛尚未通过，整体优势的证据不足。"
    quality=("自然质量约束在本样本上通过。" if c["nll_hi"]<=.05 else
             "自然质量回退超过预注册上限。" if c["nll_lo"]>.05 else "自然质量区间跨过了可接受回退上限。")
    mainrows=[]
    for base in ("recent","periodic"):
        r=comp[base]
        for k,lab,fac,p in [("acc_","检索",100,2),("nll_","NLL",1,3)]:
            suffix="%" if k=="acc_" else ""
            mainrows.append([NAMES[base]+"/"+lab,number(r[k+"baseline"]*fac,p)+suffix,number(r[k+"method"]*fac,p)+suffix,
                             number(r[k+"diff"]*fac,p,True),number(r[k+"rel_pct"],1,True)+"%",
                             interval(r,k,fac,p),f"{costs[base]['cal_seconds']:.1f} / {u['cal_seconds']:.1f}"])
    seedrows=[]
    for s in lock["config"]["seeds"]:
        x,y=seed("cross",s),seed("recent",s)
        seedrows.append([s,pct(y["acc"]),pct(x["acc"]),number(100*(x["acc"]-y["acc"]),2,True),
                         number(y["nll"],4),number(x["nll"],4)])
    trajrows=[]
    for step in lock["config"]["eval_steps"]:
        xi=next(r for r in d["trajectory"] if r["step"]==step and r["baseline"]=="recent")
        pi=next(r for r in d["trajectory"] if r["step"]==step and r["baseline"]=="periodic")
        tr=lambda r:number(100*r["acc_diff"],2,True)+" "+interval(r,"acc_",100)
        trajrows.append([step,pct(xi["acc_method"]),pct(xi["acc_baseline"]),tr(xi),pct(pi["acc_baseline"]),tr(pi)])
    rankrows=[]
    for r in d["ranks"]:
        rankrows.append(["128–159" if r["band"]=="lower" else "384–415","早 A / 中 A" if r["first"]=="early-cal_a" else "中 A / 中 B",
                         number(r["rho"],3),intr(*r["ci"],p=3),str(r["top_k_overlap"])+" / 3"])
    bandrows=[]
    for name in ("recent","cross","from_lower","from_upper"):
        x,y=(byband(name,b) for b in ("lower","upper"))
        lab=lambda r:number(100*r["acc_diff"],1,True)+" "+interval(r,"acc_",100,1)
        bandrows.append([NAMES[name],pct(x["acc_method"]),lab(x),pct(y["acc_method"]),lab(y)])
    armrows=[]
    for name in NAMES:
        ss=[r for r in d["seeds"] if r["method"]==name]
        ls={r["layers"] for r in ss}
        layout=ss[0]["layers"].replace(" ",",") if len(ls)==1 else "随种子"
        if name=="full":
            layout="0–11"
        armrows.append([NAMES[name],layout,pct(mean(r["acc"] for r in ss)),number(mean(r["nll"] for r in ss),4),
                        number(costs[name]["train_tokens_per_s"],1),number(costs[name]["eval_tokens_per_s"],1),number(costs[name]["peak_rss_mib"]/1024,2)])
    opp_hi,opp_lo=byband("from_lower","upper"),byband("from_upper","lower")
    transfer=("仅按较近档选层后，较远档相对最近时点的差为 "+number(100*opp_hi["acc_diff"],2,True)+
              " 点。仅按较远档选层后，较近档的差为 "+number(100*opp_lo["acc_diff"],2,True)+" 点。"+
              ("两个配对区间都包含零，跨档收益仍未辨明。" if all(r["acc_lo"]<=0<=r["acc_hi"] for r in (opp_hi,opp_lo)) else
               "这两项跨档比较只描述当前固定校准集。"))
    upstream=read(ROOT/"manifests/upstream.json")
    meta=next(m for m in upstream["models"] if m["revision"]==lock["models"][0])
    ctx=dict(acc_cross=pct(c["acc_method"]),acc_recent=pct(c["acc_baseline"]),acc_diff=number(100*c["acc_diff"],2,True),
             acc_ci=interval(c,"acc_",100),nll_diff=number(c["nll_diff"],4,True),nll_ci=interval(c,"nll_",1,4),
             decision=dec,abstract_end="PG-19 尾段 NLL 差为 "+number(c["nll_diff"],4,True)+" nat/token。"+dec,
             quality_statement=quality,
             core_table=table(["对照/指标","对照","双时点","绝对差","相对差","差的 95% 区间","校准秒数"],mainrows),
             seed_table=table(["种子","最近检索","双时点检索","差（点）","最近 NLL","双时点 NLL"],seedrows),
             traj_table=table(["更新步","双时点","最近","差（95% 区间）","等距","差（95% 区间）"],trajrows),
             rank_table=table(["距离 / token","比较","秩相关","95% 区间","前三交集"],rankrows),
             band_table=table(["选层方案","128–159","差（95% 区间）","384–415","差（95% 区间）"],bandrows),
             arms_table=table(["方法","全局层号","准确率","尾段 NLL","训练 tok/s","评测 tok/s","峰值 GiB"],armrows),
             rho_lower=number(rank("lower")["rho"],3),rho_upper=number(rank("upper")["rho"],3),transfer_statement=transfer,
             single_lo=task("single","lower"),single_hi=task("single","upper"),multi_lo=task("multi","lower"),multi_hi=task("multi","upper"),
             last_single=pct(mean(r["last_value_acc"] for r in d["task_controls"] if r["task"]=="single")),
             last_multi=pct(mean(r["last_value_acc"] for r in d["task_controls"] if r["task"]=="multi")),
             free_cross=pct(mean(r["free_acc"] for r in d["seeds"] if r["method"]=="cross")),
             nforwards=u["example_forwards"],nbatches=u["batched_calls"],caltokens=f"{u['cal_tokens']:,}",
             cal_cross=number(u["cal_seconds"],2),cal_recent=number(z["cal_seconds"],2),load_cross=number(u["cal_load_seconds"],2),
             load_recent=number(z["cal_load_seconds"],2),extra_weight=number(meta["files"][meta["weights"]]["size"]/2**20,1),
             train_cross=number(u["train_seconds_per_seed"],2),train_recent=number(z["train_seconds_per_seed"],2),
             full_nll=number(comp["full"]["nll_baseline"],4),vs_full_nll=number(comp["full"]["nll_diff"],4),
             mask_cases=sm["mask_cases"],wide_error=number(sm["wide_mask_max_abs"],0),unit_error=number(sm["unit_window_remote_effect"],0),
             dense_effect=number(sm["dense_remote_effect"],3),future_error=number(sm["future_effect"],0),
             catch_statement="双时点相对最近时点的 PG-19 NLL 差在 0、2、4 步依次为 "+
                             "、".join(number(r["nll_diff"],4,True) for r in d["trajectory"] if r["baseline"]=="recent")+
                             " nat/token。自然文本损失的相对次序在前两次更新间反转。这三个观测点尚不能确定持续追平的步数。",
             next_experiment="下一项实验应固定 160M、512-token、64-token 窗口及当前两种布局，延长同序继续训练，在新的书与检索题上测第 16、64、256、1,024 步。若自然损失差逐步消退且检索差保持，支持短期适配效应；若两者持续分离，则支持布局带来了质量取舍。独立校准批次可检验选层的可重复性。正式配置还覆盖 2,048 token、1,536 道盲题和 64 本新测试书；410M 与第二种自然材料的迁移效果仍待实测。")
    src=(PAPER/"template.html").read_text(encoding="utf-8")
    return re.sub(r"\{\{(\w+)\}\}",lambda m:str(ctx[m[1]]),src)


def print_pdf(browser):
    paths=[browser,shutil.which("chromium"),shutil.which("google-chrome"),shutil.which("msedge"),
           r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
           "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    exe=next((str(p) for p in paths if p and Path(p).is_file()),None)
    if not exe:
        raise SystemExit("Use --browser PATH to an installed Chromium/Edge/Chrome executable.")
    path=ROOT/".cache"/"paper-render"
    path.mkdir(parents=True,exist_ok=True)
    target=path/"global-layers.pdf"
    target.unlink(missing_ok=True)
    subprocess.run([exe,"--headless","--disable-gpu","--no-first-run","--disable-extensions",
                    "--disable-background-networking","--disable-crash-reporter","--no-pdf-header-footer",
                    "--user-data-dir="+str(path/"browser-profile"),"--print-to-pdf="+str(target),
                    (PAPER/"draft.html").as_uri()],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=120)
    if not target.is_file() or target.stat().st_size<10000:
        raise RuntimeError("Browser did not produce a complete PDF")
    shutil.copyfile(target,PAPER/"global-layers.pdf")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--pdf",action="store_true")
    p.add_argument("--browser")
    a=p.parse_args()
    (PAPER/"draft.html").write_text(render(),encoding="utf-8")
    if a.pdf:
        print_pdf(a.browser)
