# 第 03 题终审

**审查日期 2026-12-03。结论通过终审，作为独立研究报告和复现包发布。** 原任务的检索收益能够复算。原生成器允许通过键尾识别目标记录，不能单凭该分数认定键值绑定。我们复跑两个主布局，并在补充的同前缀轮换查询中观察到较小的检索差。PG-19 的质量约束仍未通过。对“跨时点平均是否优于仅早期或更长训练”保持未定。没有会议或期刊同行评审记录。

## 主张、证据、复核

| 稿件位置与主张 | 对照、分母或假设 | 原始证据 | 复核入口 | 状态及终审修订 |
|---|---|---|---|---|
| 摘要、表 I。原生成器上双时点 71.53%，中期 52.78% | 48 题，12 题 × 2 任务 × 2 距离档。三个配对训练顺序，题目由全部种子共用。差为双时点减中期 | [逐题日志](evidence/pilot/arms/) · [主表](evidence/pilot/tables/core.csv) | `python scripts/final_audit.py` 及[重放入口](scripts/run_final_review.py) | 通过。差 +18.75 个百分点，95% 区间 [6.25, 31.94]，相对变化 +35.53% 以 52.78% 的未舍入值为分母。论文明确这个结果只适用于原生成器上的四选一任务 |
| 摘要、表 I。PG-19 质量门槛 | 12 本官方测试书各一个窗口，每窗最后 64 token 取平均，等权平均书及种子。回退容限 +0.05 nat/token | [书级损失](evidence/pilot/arms/) · [书与窗口](evidence/pilot/manifests/test-excerpts.jsonl) | 同一独立表复算和逐书重放 | 通过。双时点 3.5372，中期 3.4449，差 +0.0923，95% [0.0365, 0.1605]，相对 +2.68%。下界小于、上界大于容限。检索下界超过 +5 点，联合优势证据不足。也未满足协议中的明确超容限退化判据 |
| 摘要、方法及结果。真实早/中权重及层选择 | EleutherAI 非去重 Pythia-160M，16,000 / 72,000 步。12 层选 3。两时点在 A 上排序，中期和早期对照各自合并 A+B | [不可变修订](manifests/upstream.json) · [校准原始损失](evidence/pilot/calibration/) · [冻结布局](evidence/pilot/selection.json) | `study.select` 四份原始扫描和 `scripts/audit.py` 独立重排 | 通过。两时点、仅早期、仅较远档都选出 4/8/10。中期选 5/8/9。结构对照在日志中冻结。相同布局/种子只实际训练一次，27 个逻辑组合对应 21 个实际运行，不能把别名当重复验证 |
| 相关工作与增量 | Tang 的干预从全滑窗出发开启一层全局，解码全开，实验是 Qwen3/LongMemEval。Liu 等改变窗口/注意力机制，Li 等以 KL 信号蒸馏，Lan 等联合优化布局和恢复权重 | [文献及作者代码核对](RELATED_WORK.md) · [Tang 正文及附录](https://arxiv.org/html/2606.27791v1) · [共同参考文献](paper/ieee/refs.bib) | 对照正文 §3、附录 A、GitLab 作者公开提交及后续一手论文 | 原稿没有报告复现原作者的数值。终稿把增量写为完整校准策略在同轨迹上等预算对照。没有声称首创逐层损失、继续训练或混合布局选择 |
| 基线公平性与因果归因 | 双时点 A 复用两次，最近 A+B 不重合。每份 8 条 × 13 次干预/参考，512 tokens。各 208 次样本、52 次批前向、106,496 个输入 token。比较两种整体策略 | [逐阶段计时](evidence/pilot/calibration/) · [数据流](evidence/pilot/manifests/) · [协议](PROTOCOL.md) | 重放时比较对应哈希与训练流，独立脚本校验步数和标签数 | 通过。双时点只见 8 条唯一校准题，中期见 16 条且聚合损失后排名。相同预算不消除样本多样性和聚合规则的差别。训练由同一中期权重、同一 AdamW、同种子逐 token 同序，4 次步进、2,048 输入、2,044 标签 |
| 数据隔离与构造捷径 | 开发、A、B、盲测的键、模板和离散距离余量按规则隔离。四候选、背景和键位编码规则共享 | [划分](evidence/pilot/manifests/) · [生成器](study/data.py) · [逐题捷径结果](evidence/final-review/shortcut.jsonl) | `python scripts/review_stats.py --shortcut` 使用固定分词器，删除终端查询后按键尾 `b/g/m/s` 找记录 | 原检索语义收窄。48/48 均能由这条规则解出，其中 24/24 为多干扰题。不能推断网络内部实际用过该捷径。只答最后记录在原单键题为 100%，多干扰 8/24。历史 pilot 字节保留。未运行的 formal/transfer 配置显式打乱键角色，作为前瞻修正 |
| 补充轮换查询 | 24 独立记录族，每族前缀不变、查询四个键各一次。四个正确颜色各出现一次，任何每族固定答案为 25%。三个配对训练顺序只用预先冻结的层，96 查询共用 | [补充封存](REVIEW_PROTOCOL.md) · [六份预测](evidence/final-review/) · [补充汇总](evidence/final-review/rotation-summary.json) | 训练重放第四步调用上述测试，`scripts/review_stats.py` 以 5,000 次整族和配对种子重抽 | 通过。36.11% 与 28.13%，差 +7.99 点，95% [1.38, 14.58]。每族/种子至少输出两种预测的比例为 44.4% 和 22.2%，两法均没有四题全对的族/种子。多项设计一起改变，区间不可用于估计捷径的单一因果影响 |
| 自然文本与泄漏 | PG-19 官方书级训练、开发和测试 ID 分离。规划 12、3、12 本，训练流实际覆盖 7 本。切片只用各自分区 | [书清单](evidence/pilot/manifests/books.json) · [实际训练流](evidence/pilot/manifests/) · [The Pile 的 Gutenberg loader](https://github.com/EleutherAI/the-pile/blob/df97f8651ae3da658b19659b3ceaa6a34b0fc014/the_pile/datasets.py) | `scripts/audit.py` 核对 ID 和切片，模型与书文件公开摘要复验 | 通过继续训练分区隔离。Pile 中 Gutenberg 直接读取 PG-19 train，其他预训练来源的版本与片段交叉未穷查。稿件明示限制，不把此书集表述为对基座完全新颖 |
| 相关性、跨距离与追平 | 12 层，以同批 A 早/中秩相关。每档四题，按任务配对重抽校准题 1,000 次。跨档是探索性检验 | [秩和原始 NLL](evidence/pilot/selection.json) · [分档](evidence/pilot/tables/by_band.csv) · [轨迹](evidence/pilot/tables/trajectory.csv) | `study.select ... seal`、`study.report`、`scripts/ieee_data.py` | 较近 rho 0.245（[-0.049, 0.776]），较远 0.790（[0.476, 0.853]），前三交集 0、2。两个跨档消融区间含零。四步内中期、等距均未追平检索点估计，无法估计更晚的追平步数。共同色阶图重生自逐层值 |
| 统计方法与不确定性 | 配对交叉百分位 bootstrap 5,000 次，训练顺序种子等权，按任务和距离档抽题或整本抽书。各法及种子共享同一组重抽 ID。三种子共享盲集 | [方案](PROTOCOL.md) · [原表脚本](study/report.py) · [独立估计](scripts/final_audit.py) | 从原始日志重做区间。独立循环实现核对 recent、periodic 和 full 各两指标，容差 1e-12 | 通过。区间条件于冻结布局、轨迹和生成器，无法定量覆盖重新抽校准、模板或检查点的变异。次要比较未校正。独立样本单位是题、书或补充记录族，不能把同一题在三个种子下计作三道独立题 |
| 性能成本 | 8 线程 Ryzen 7 8845HS，CPU FP32、SDPA 稠密布尔局部掩码。吞吐为活跃更新 token 除以真实记录秒，峰值为进程 RSS | [训练逐步时间](evidence/pilot/arms/) · [原始汇总](evidence/pilot/tables/costs.csv) | `study.report` 复算，保留历史运行钟，终审重跑不用自身计时替换 | 双时点/中期校准前向 53.46 / 54.93 秒，训练 98.9 / 96.6 token/s，峰值 4.27 / 4.26 GiB。早期额外权重文件 649,308,728 字节（619.2 MiB）。机器负载变化可影响上述计时。GPU 显存和稀疏内核没有实测 |
| 数学假设及公式 | 自然数 $T,W,q,k$，零起始，$q<T$，窗含自身。直接单层位置对，每头每条无填充序列。任意两个布局需总层数、全局层数相等 | [Lean 源码及对应说明](lean/) · [终审构建](evidence/final-review/lean-build.txt) · [公理记录](evidence/final-review/lean-axioms.txt) | `lake build` 和 `lake env lean Visibility.lean`，版本 4.19.0，仅 Std | 通过。七条定理的依赖在 `propext`、`Classical.choice`、`Quot.sound` 内。无 `sorry`、`admit` 或自设公理。计数命题只约束掩码，性能和层重要性仍由经验测试判断 |

## 实跑范围与两版对齐

- 从完整提交 `1068fbbc967abbf8047b8488a418bc5f552d3ec0` 干净检出，独建 CPython 3.13.13 环境并安装锁定的 26 项依赖。复用本机已缓存的公开输入字节，在检出目录按内容哈希重新验证。四个逐层扫描文件哈希及选层 JSON 与历史完全一致。对 `4/8/10`、`5/8/9` 在种子 17/41/73 各从真实中期权重跑四个更新，初始和第 2、4 步的逐题/逐书观测，以及训练损失、梯度范数和批次摘要，与原精度数据逐值一致。另 15 个物理布局/种子在终审核验已有日志。用独立安装解释器重算了原始所有表，干净副本的 Git 差异为空。[六次重放摘要](evidence/final-review/) · [独立终审输出](evidence/final-review/numerical-audit.txt)
- 补充方案在 `480e242e1a88e77036c102f052c70836ced7f54d` 封存。报告为小试和探索性补证。正式预算、410M、2,048-token、WikiText 和更长训练保持未测状态，迁移输入仅作格式和长度检查。
- 两版入口使用 IEEEtran 1.8b 的 conference 默认双栏，共用正文结构、全部方程、标号、生成表、图数据与 IEEEtran.bst 参考文献。用 Tectonic 编译，逐页用 Poppler 栅格化检查标题、双栏正文、图表、公式、数字列和中英参考文献。脚本比较两个编译产物的标号与参考文献顺序，并抽查 PDF 中的刻度与主数字。[双语检查日志](evidence/final-review/pdf-check.json)
- 署名按已确认的梁家聪（Jiacong Liang），课题提出、对照和判据要求归署名者。论文披露 Codex 在实验、证明、统计与双语文本中的作用。软件和 Lean 使用 MIT，当前论文与自制图使用 CC BY 4.0，保留既有授权。当前代码树仅含本课题，无基座权重、书籍正文、客户端凭证或本机缓存。[许可范围](LICENSES/README.md) · [第三方材料](THIRD_PARTY.md)

```sh
python reproduce.py --verify evidence/SHA256SUMS
python scripts/audit.py
python reproduce.py --tables evidence/pilot
python scripts/run_final_review.py
python scripts/build_ieee.py
```
