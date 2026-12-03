"""One local entry point for the registered experiments (Python 3.13)."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def executable(transfer):
    if sys.version_info[:2] != (3,13):
        raise SystemExit("Use CPython 3.13; the recorded interpreter is 3.13.13.")
    env = ROOT/".venv"
    py = env/("Scripts/python.exe" if os.name == "nt" else "bin/python")
    uv = shutil.which("uv")
    if not py.is_file():
        if uv:
            subprocess.run([uv,"venv","--python",sys.executable,str(env)],check=True)
        else:
            subprocess.run([sys.executable,"-m","venv",str(env)],check=True)
    req = ROOT/("requirements-transfer.txt" if transfer else "requirements.lock.txt")
    # Try the pinned environment first, including transitives. Install only when needed.
    check = """import importlib.metadata as m, pathlib, sys
files=[pathlib.Path('requirements.lock.txt')]
if sys.argv[1]=='1': files.append(pathlib.Path('requirements-transfer.txt'))
try:
 for f in files:
  for x in f.read_text(encoding='utf-8-sig').splitlines():
   if '==' in x:
    k,v=x.split('=='); assert m.version(k).split('+')[0]==v
except (m.PackageNotFoundError, AssertionError): sys.exit(1)
"""
    if subprocess.run([str(py),"-c",check,str(int(transfer))],cwd=ROOT).returncode:
        cmd = [uv,"pip","install","--python",str(py)] if uv else [str(py),"-m","pip","install"]
        subprocess.run(cmd+["-r",str(req)],cwd=ROOT,check=True)
    return str(py)


def run():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile",choices=["pilot","formal","transfer"],default="pilot")
    p.add_argument("--out",type=Path,help="Separate output directory, defaults to runs/PROFILE")
    p.add_argument("--device",default="cpu",choices=["cpu","cuda"])
    p.add_argument("--tables",type=Path,help="Only rebuild tables from an existing run")
    p.add_argument("--verify",type=Path,help="Verify a released SHA256SUMS file without model dependencies")
    a=p.parse_args()
    if a.verify:
        for line in a.verify.resolve().read_text(encoding="utf-8").splitlines():
            dig,name=line.split("  ",1)
            path=(ROOT/name).resolve()
            if not path.is_relative_to(ROOT):
                raise SystemExit(f"Manifest member is outside the repository: {name}")
            with path.open("rb") as f:
                if hashlib.file_digest(f,"sha256").hexdigest()!=dig:
                    raise SystemExit(f"SHA-256 mismatch: {name}")
        print("Verified all registered SHA-256 checksums.")
        return
    py=executable(a.profile=="transfer" and not a.tables)
    env={**os.environ,"TOKENIZERS_PARALLELISM":"false","PYTHONUTF8":"1","CUBLAS_WORKSPACE_CONFIG":":4096:8"}
    def call(mod,*args):
        subprocess.run([py,"-u","-m",mod,*map(str,args)],check=True,cwd=ROOT,env=env)
    if a.tables:
        call("study.report",a.tables.resolve())
        return
    cfgpath=ROOT/"configs"/(a.profile+".json")
    cfg=read(cfgpath)
    out=(a.out or (ROOT/"runs"/a.profile)).resolve()
    out.mkdir(parents=True,exist_ok=True)
    cal=out/"calibration"
    call("study.fetch",cfgpath)
    if not (out/"smoke.json").is_file():
        call("study.smoke",cfgpath,out/"smoke.json","--device",a.device)
    lockpath=out/"protocol-lock.json"
    if not lockpath.is_file():
        call("study.prepare",cfgpath,out)
    lock=read(lockpath)
    assert lock["config"]==cfg and lock["protocol"]==hashlib.sha256((ROOT/"PROTOCOL.md").read_bytes()).hexdigest()
    for era in ("early","mid"):
        cost=cal/(era+"-cost.json")
        if not cost.is_file():
            call("study.select",cfgpath,cal,era,"--device",a.device)
        assert read(cost)["resources"]["device"]==a.device
    if not (out/"selection.json").is_file():
        call("study.select",cfgpath,cal,"seal")
    selection=read(out/"selection.json")
    for seed,methods in selection["layouts"].items():
        layouts={}
        for name,layers in methods.items():
            layouts.setdefault(tuple(layers),[]).append(name)
        for combo,names in layouts.items():
            arm=out/"arms"/(seed+"-"+"-".join(map(str,combo))+".json")
            if arm.is_file():
                d=read(arm)
                assert d["methods"]==names and d["resources"]["device"]==a.device
                assert d["selection_sha256"]==hashlib.sha256((out/"selection.json").read_bytes()).hexdigest()
                continue
            print(f"Seed {seed}, layers {list(combo)}, {', '.join(names)}",flush=True)
            call("study.train",cfgpath,out,seed,*names,"--device",a.device)
    call("study.report",out)


if __name__=="__main__":
    run()
