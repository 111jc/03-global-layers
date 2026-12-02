# 用早期检查点选择全局注意力层

本仓库研究同一 Pythia 训练轨迹中，早期的层敏感性是否有助于选择继续预训练时保留的全局层。完成的 CPU 小试使用真实 Pythia-160M 权重、3/12 个全局层、512-token 上下文、64-token 因果窗和三个配对种子。

<!-- RESULT_START -->
**小试结论为检索获益，整体优势证据不足。** 四步继续训练后，双时点布局在远距检索上为 71.53%，最近时点为 52.78%。差为 +18.75 个百分点（95% 配对区间 [+6.25, +31.94]）。PG-19 尾段 NLL 差为 +0.0923 nat/token（95% 区间 [+0.0365, +0.1605]）。盲测含 48 道独立题目与 12 本书；每个布局每个种子训练 2,048 个输入 token。
<!-- RESULT_END -->

[论文初稿 PDF](paper/global-layers.pdf) · [可编辑 HTML](paper/draft.html) · [预注册](PROTOCOL.md) · [相关工作与作者代码](RELATED_WORK.md) · [源码与数据许可](THIRD_PARTY.md)

## 最小复现

在仓库根目录、CPython 3.13.13 中运行一条命令。

```sh
python reproduce.py
```

入口在项目内准备 .venv，优先复用系统 uv，亦支持标准库 venv 和 pip。从公开上游按不可变修订下载并验证两份权重和所需 PG-19 书籍，从开发集检查一直运行到盲测制表。默认用 CPU；新结果写到 runs/pilot/，已发布证据保存在 evidence/pilot/。两份权重合计约 1.21 GiB，需另留 PyTorch 环境、下载缓存与运行内存空间。数据源访问和系统负载会影响总耗时。

## 复核已有证据

```sh
python reproduce.py --verify evidence/SHA256SUMS
python scripts/audit.py
python reproduce.py --tables evidence/pilot
```

前两条只使用 Python 标准库。校验和逐文件覆盖封存的代码、原始输入清单、逐题/逐书日志、生成表和论文文件。独立审计按原始层损失重选布局，核对分组、配对训练流和全部末步主表数值。第三条重算配对 bootstrap 和完整表格，不加载模型。计时和进程内存随运行条件变化，复跑使用自身的实测值。

发布前已重算全部统计表，并从中期权重独立重放两种主布局的首个盲测批次。四道题的候选 logits 与全词表答案 NLL 都与零步日志逐值相同。[审计输出](evidence/audit.txt) · [真实权重重放](evidence/replay.json) · [33 个实下载文件的 SHA-256](evidence/pilot/input-sha256.csv)

| 入口 | 可核查内容 |
|---|---|
| [上游文件](manifests/upstream.json) · [本次协议锁](evidence/pilot/protocol-lock.json) | 模型提交与文件摘要、PG-19 对象代次和 MD5、数据/依赖/文档指纹 |
| [划分与训练流](evidence/pilot/manifests/) | 键、模板、精确距离、单项 token 摘要，官方书号、token 区间，以及每个种子的四批训练样本 |
| [原始校准分](evidence/pilot/calibration/) · [冻结层号](evidence/pilot/selection.json) | 逐题逐层的全词表 NLL、全开参考、各档秩和相关区间、各方案独立部署成本 |
| [零步盲测](evidence/pilot/initial/) · [继续训练与末步盲测](evidence/pilot/arms/) | 锁定层号的逐步训练损失/梯度/时间，逐题候选 logits 与命中、逐书尾段损失、真实系统峰值。相同布局的别名在 methods 字段 |
| [主表](evidence/pilot/tables/core.csv) · [逐种子](evidence/pilot/tables/seeds.csv) · [轨迹](evidence/pilot/tables/trajectory.csv) | 差值统一为本法减对照，准确率在 CSV 为 0 至 1，rel_pct 为相对变化百分数。论文把绝对准确率差换算为百分点 |
| [分档](evidence/pilot/tables/by_band.csv) · [分任务](evidence/pilot/tables/by_cell.csv) · [秩相关](evidence/pilot/tables/rank_correlations.csv) · [成本](evidence/pilot/tables/costs.csv) | 跨档收益、两种任务、校准采样稳定性、训练/评测吞吐、进程峰值 RSS 与 CUDA 指标 |
| [开发检查](evidence/pilot/smoke.json) · [机器记录](evidence/hardware.json) · [Lean 证明](lean/) | 原生 logits 对照、窗口边界、远处扰动反例；CPU 与显存口径、定理假设及公理输出 |

预注册提交为 `35c6e62`，锁定选择和盲测执行代码的提交为 `3ebf548`。前者含开发集观测，后者封存各方案、合成题与自然书籍的清单及训练顺序，两者均先于任何盲测结果。盲测种子间重复使用相同试题，统计时按题和书配对。

## 正式训练与可迁移性

```sh
python reproduce.py --profile formal --device cuda
python reproduce.py --profile transfer --device cuda
```

[正式 160M](configs/formal.json) 配置覆盖 512、1,024、2,048 token，每个种子/布局 1,024 次更新。[410M 迁移](configs/transfer.json) 运行 2,048 次更新，保留 6/24 个全局层，另测 WikiText-2 raw 的测试文章。两份配置用同一批新的 64 本官方测试书，与 12 本小试测试书隔离。更大配置的训练精度、收敛步数、稀疏内核效率尚待实测；用于论文核心表的数字全部来自 pilot。

已校验 410M 两个修订的配置、分词器、三个开发长度以及 WikiText-2 raw 的 34 篇合格测试文章。输入检查没有生成迁移精度。正式 160M 的每个种子与布局需训练 4,890,624 个输入 token，410M 为 9,783,296 个。[迁移输入检查记录](evidence/transfer-inputs.json)

CUDA 运行需使用带 CUDA 的同版本 PyTorch 2.8.0 和匹配设备。默认 CPU 参考实现也可运行上述预算。后端始终是 SDPA 加显式稠密局部掩码，每个进程同步计时。CUDA 可用并实际执行时记录 PyTorch 分配/保留峰值，CPU 运行的这两项为空。正式环境的吞吐和显存以实际作业为准。

## 证明、图与排版

Lean 通过 elan 或官方 Lean 4.19.0 发行包提供。在 lean/ 下运行 `lake build` 和 `lake env lean Visibility.lean`。工具链、前提、代码映射和边界测试见 [证明说明](lean/README.md)。[构建日志](evidence/lean-build.txt) · [七个定理的公理输出](evidence/lean-axioms.txt)

层秩图按校准 A 的真实名次作色。装有 matplotlib 3.10.7 的 Python 可运行 `python scripts/rank_figure.py`。运行 `python scripts/build_paper.py --pdf` 可从表和模板生成 HTML、PDF，PDF 排版需要本机 Chromium/Edge/Chrome 与支持中文的字体。浏览器路径可通过 `--browser` 指定。模板与生成器位于 [论文目录](paper/) 和 [排版脚本](scripts/build_paper.py)。

PG-19 官方测试书独立于本次继续训练；基座 The Pile 有 Gutenberg 训练书来源，其他文集可能含相同测试文本。本库仅分发原创代码、证据及获取清单。[PG-19 数据说明](https://github.com/google-deepmind/pg19) · [Pythia 论文](https://arxiv.org/abs/2304.01373)
