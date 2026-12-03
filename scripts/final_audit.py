"""Numerical review of the released evidence using a second implementation of the core estimator."""
import csv
import math
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from study.io_utils import fingerprint, read, rows, sha
from scripts.final_replay import projection
from scripts.review_stats import calculate


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def endpoint_cells(data, name):
    cells = defaultdict(dict)
    if name == "accuracy":
        for item in data["retrieval"]:
            cells[item["length"], item["band"], item["task"]][item["id"]] = item["correct"]
    else:
        by_book = defaultdict(list)
        for item in data["natural"]:
            assert item["corpus"] == "pg19" and item["n_tokens"] == 64
            by_book[item["id"]].append(item["nll"])
        cells["pg19"] = {k: mean(v) for k, v in by_book.items()}
    return cells


def reference_stat(arms, base, name):
    left = [endpoint_cells(pair["cross"], name) for pair in arms]
    right = [endpoint_cells(pair[base], name) for pair in arms]
    chosen_keys = sorted(left[0])
    cells = []
    for key in chosen_keys:
        ids = sorted(left[0][key])
        assert all(sorted(study[key]) == ids for study in left + right)
        cells.append([[(a[key][i], b[key][i]) for i in ids] for a, b in zip(left, right, strict=True)])
    mean_at = lambda j: mean(mean(value[j] for run in cell for value in run) for cell in cells)
    mean_method, mean_base = mean_at(0), mean_at(1)

    # Explicit crossed bootstrap. One item draw per cell is shared by the
    # selected seed replicates; each (seed, item) comparison remains paired.
    rng = np.random.default_rng(91231)
    ns = len(arms)
    S = rng.integers(ns, size=(5000, ns))
    I = [rng.integers(len(cell[0]), size=(5000, len(cell[0]))) for cell in cells]
    delta_cells = [[[a-b for a, b in arm] for arm in cell] for cell in cells]
    draws = []
    for j, sampled_seeds in enumerate(S.tolist()):
        components = []
        for cell, draw_ids in zip(delta_cells, I, strict=True):
            sample = draw_ids[j].tolist()
            components.append(mean(cell[s][i] for s in sampled_seeds for i in sample))
        draws.append(mean(components))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return mean_method, mean_base, mean_method-mean_base, float(lo), float(hi)


def check():
    subprocess.run([sys.executable, str(ROOT/"scripts/audit.py")], check=True)
    pilot = ROOT/"evidence/pilot"
    review = ROOT/"evidence/final-review"
    selection = read(pilot/"selection.json")
    assert set(selection["inputs"]) == {"early-cal_a.jsonl", "early-cal_b.jsonl", "mid-cal_a.jsonl", "mid-cal_b.jsonl"}
    cal = {era: read(pilot/"calibration"/f"{era}-cost.json") for era in ("early", "mid")}
    assert [cal[era]["model"]["step"] for era in ("early", "mid")] == [16000, 72000]
    summary = read(pilot/"tables/summary.json")
    for method in ("cross", "recent"):
        cost = next(r for r in summary["costs"] if r["method"] == method)
        assert (cost["example_forwards"], cost["batched_calls"], cost["cal_tokens"]) == (208, 52, 106496)
    arms = []
    for seed in (17, 41, 73):
        by_method = {}
        choices = selection["layouts"][str(seed)]
        assert choices["cross"] == choices["early"] == choices["from_upper"] == [4, 8, 10]
        assert choices["recent"] == [5, 8, 9] and choices["periodic"] == [3, 7, 11]
        for method in ("cross", "recent", "periodic", "full"):
            path = pilot/"arms"/f"{seed}-{'-'.join(map(str, choices[method]))}.json"
            log = read(path)
            by_method[method] = log["eval"]["4"]
            assert len(log["train"]) == 4
            assert sum(x["input_tokens"] for x in log["train"]) == 2048
            assert sum(x["labels"] for x in log["train"]) == 2044
            if method in ("cross", "recent"):
                proof = read(review/f"replay-{seed}-{method}.json")
                digest = fingerprint(projection(log))
                assert proof["scientific_sha256_original"] == proof["scientific_sha256_replay"] == digest
                assert proof["raw_original_sha256"] == sha(path)
                assert proof["initial_scores_exact"] and proof["exact_scientific_replay"]
                assert proof["calibration_files"] == selection["inputs"]
        arms.append(by_method)
    for base in ("recent", "periodic", "full"):
        expected = next(r for r in summary["core"] if r["baseline"] == base)
        for name, prefix in (("accuracy", "acc_"), ("NLL", "nll_")):
            vals = reference_stat(arms, base, name)
            want = [expected[prefix+k] for k in ("method","baseline","diff","lo","hi")]
            assert all(math.isclose(a,b,abs_tol=1e-12) for a,b in zip(vals,want,strict=True)), (base,name,vals,want)
            assert math.isclose(expected[prefix+"rel_pct"], 100*vals[2]/vals[1], abs_tol=1e-12)
    sup = calculate(review)
    assert sup == read(review/"rotation-summary.json")
    shortcut = rows(review/"shortcut.jsonl")
    assert len(shortcut) == 48 and all(r["correct"] for r in shortcut)
    assert sum(r["task"] == "multi" for r in shortcut) == 24
    assert len({r["id"] for r in shortcut}) == 48
    assert sup["diff"] > 0 and sup["ci"][0] > 0
    assert summary["status"]["recent"] == {"final": "insufficient", "catch_up_step": None}

    lean = (ROOT/"lean/Visibility.lean").read_text(encoding="utf-8")
    assert not re.search(r"\b(sorry|admit|axiom|unsafe|native_decide)\b", lean)
    axioms = (review/"lean-axioms.txt").read_text(encoding="utf-8-sig")
    matches = re.findall(r"'Visibility\.(\w+)' depends on axioms: \[([^\]]*)\]", axioms)
    assert len(matches) == 7
    for _, names in matches:
        assert set(names.split(", ")) <= {"propext", "Classical.choice", "Quot.sound"}
    assert "Build completed successfully" in (review/"lean-build.txt").read_text(encoding="utf-8-sig")

    print("PASS six primary model/seed replays plus four calibration sweeps and zero-step scores")
    print("PASS independent macro means, relative changes and 5000-draw intervals for six contrasts")
    print("PASS query removal control, 24 matched prefix families, and family-bootstrap replay")
    print("PASS seven Lean axiom records with only standard kernel assumptions")


if __name__ == "__main__":
    check()
