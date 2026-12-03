"""Repeat the primary replay and query-rotation supplement in an isolated output directory."""
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from reproduce import executable


def run(out):
    py = executable(False)
    env = {**os.environ, "TOKENIZERS_PARALLELISM": "false", "PYTHONUTF8": "1"}
    cfg = ROOT/"configs/pilot.json"

    def call(*args):
        subprocess.run([py, "-u", *map(str, args)], cwd=ROOT, env=env, check=True)

    out.mkdir(parents=True, exist_ok=True)
    supplement = out/"final-review"
    call("-m", "study.fetch", cfg)
    call("-m", "study.smoke", cfg, out/"smoke.json")
    call("-m", "study.prepare", cfg, out)
    for phase in ("early", "mid", "seal"):
        call("-m", "study.select", cfg, out/"calibration", phase)
    call("scripts/review_stats.py", "--shortcut", "--raw", supplement)
    for seed in (17, 41, 73):
        for method in ("cross", "recent"):
            call("scripts/final_replay.py", "--out", out, "--evidence", supplement, "--seed", seed, "--method", method)
    call("scripts/review_stats.py", "--raw", supplement)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT/"runs/final-review")
    out_dir = p.parse_args().out.resolve()
    if out_dir.exists() and any(out_dir.iterdir()):
        raise SystemExit("Choose an empty --out directory for the new scientific replay.")
    run(out_dir)
