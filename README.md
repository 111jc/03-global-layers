# 用早期检查点选择全局注意力层

**Choosing Global Attention Layers from Early Checkpoints: A Paired Pythia-160M Pilot**

梁家聪 · Jiacong Liang · 独立研究报告 / Independent research report · v1.0.0

[中文双栏论文](paper/ieee/zh.pdf) · [English paper](paper/ieee/en.pdf) · [IEEEtran 源码](paper/ieee/) · [终审报告](AUDIT.md) · [Cite this work](CITATION.cff)

[GitHub Release v1.0.0](https://github.com/111jc/03-global-layers/releases/tag/v1.0.0) · [复现包版本 DOI 10.5281/zenodo.24773892](https://doi.org/10.5281/zenodo.24773892) · [发布回执](RELEASE_RECEIPT.md)

同一条 Pythia-160M 轨迹的第 16,000 步和第 72,000 步用于选层。双时点与仅中期各用 208 次样本前向，保留三层全局注意力，并从中期权重配对继续训练四步。在历史四选一任务上，准确率为 71.53% 和 52.78%，差 +18.75 个百分点（95% [6.25, 31.94]）。PG-19 尾段 NLL 差 +0.0923 nat/token（[0.0365, 0.1605]），质量区间跨过预设 +0.05 上限。仅早期法选出了同一组层。

原任务的键尾能泄漏目标记录，删除查询后按键尾作答可以答对 48/48。终审补充 24 个固定记录前缀，每个轮换四个查询。双时点与中期准确率为 36.11% 和 28.13%，差 +7.99 点（95% [1.38, 14.58]）。补充实验结果只覆盖固定的两种布局。长期适配和跨时点平均的单独贡献仍待确定。[终审数据](evidence/final-review/) · [历史检索与自然文本原始日志](evidence/pilot/arms/)

The two-checkpoint layout scored 71.53% versus 52.78% on the registered four-choice generator, with PG-19 tail NLL higher by 0.0923 nats/token. The NLL interval spans the prespecified quality margin. A key-suffix shortcut solves all original items without the query. On a supplementary 24-family query-rotation test, the difference shrinks to +7.99 points (95% interval [1.38, 14.58]). Early-only selection returns the same layout.

## 复现 / Reproduce

Use CPython 3.13.13 from the repository root. The entry point creates a pinned environment, verifies two public checkpoints and PG-19 objects, calibrates the selectors, scores the paired arms and rebuilds tables. The CPU pilot uses about 1.21 GiB of downloaded weights. New logs default to `runs/pilot/`.

```sh
python reproduce.py
```

```sh
python reproduce.py --verify evidence/SHA256SUMS
python scripts/audit.py
python reproduce.py --tables evidence/pilot
python scripts/run_final_review.py
python scripts/build_ieee.py
```

The first two audit commands require only the standard library. The table-only command uses pinned NumPy without loading a model. `run_final_review.py` replays the six primary runs and all four calibration sweeps, validates the original measurements, and scores the supplementary query rotation into a new directory. Per-item numerical identity in the review was observed on the original CPU and pinned environment. Other systems may have different floating-point behavior. To run the independent review calculations with NumPy installed, use `python scripts/final_audit.py`.

The bilingual TeX entries share evidence-generated tables, rank-plot data and an IEEEtran BibTeX file. The TeX source guide specifies Tectonic and XeLaTeX with font fallbacks. Run `lake build` and `lake env lean Visibility.lean` under `lean/` with Lean 4.19.0. [Paper source guide](paper/ieee/README.md) · [Proof assumptions](lean/README.md)

## Evidence and scope

| Location | Contents |
|---|---|
| [PROTOCOL.md](PROTOCOL.md) · [REVIEW_PROTOCOL.md](REVIEW_PROTOCOL.md) | Local prospective protocol and frozen supplementary metric |
| [Manifests](evidence/pilot/manifests/) · [Inputs](manifests/upstream.json) | Disjoint splits, exact token streams, immutable revisions and input digests |
| [Calibration](evidence/pilot/calibration/) · [Selection](evidence/pilot/selection.json) | Per-layer NLL interventions, budget and all layouts |
| [Pilot tables](evidence/pilot/tables/) · [Final review](evidence/final-review/) | Raw-derived effects, 95% intervals, per-seed values, peak CPU RSS and replay evidence |
| [Literature audit](RELATED_WORK.md) · [Licenses](LICENSES/README.md) · [Upstream terms](THIRD_PARTY.md) | Source and permission checks, model and dataset terms |

The archived pilot holds one model size, 512-token context, a 64-token window and four optimizer updates. Only CPU/dense-mask costs were recorded. PG-19 test and continued-pretraining books are separated by official book ID. The Pile includes PG-19 training material, and other base-model sources may contain related test text. The `formal` and `transfer` profiles shuffle record key roles prospectively and have no model results in this edition. Transfer input checks cover 410M and WikiText-2. [Formal config](configs/formal.json) · [Transfer config](configs/transfer.json) · [Input checks](evidence/transfer-inputs.json)

The historical draft is available at commit `1068fbb`. License scope is MIT for original code and Lean proofs and CC BY 4.0 for the current paper and original figures. This release contains one research report in two languages. The Zenodo object is the reproducibility package.
