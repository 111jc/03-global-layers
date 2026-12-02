# 文献核对与复现边界

检索日期为 2026-12-02。入口为题给两篇混合注意力论文、Pythia 论文与 PG-19 来源。逐项核对方法、实验条件及可取得的作者仓库；以下数字只描述原作者的实验。

| 工作 | 与本研究共同点 | 作者得到的结论 | 本题新增的可检验变量 |
|---|---|---|---|
| Tang 等，NLL-Guided Full-Attention Layer Selection，2026 | 逐层改变注意力范围，用答案 NLL 选固定数量全局层 | Qwen3-4B-Thinking 在 LongMemEval 上，1/4 全局层为 64.6%，1/2 周期布局为 65.0%。论文方法及附录从全滑窗逐层开启全局，prefill 保留前 10 个位置，decode 全开 | 以全局模型为参考逐层关闭；两真实训练时点的秩平均是否胜过两份中期样本；选定后更新所有权重。[正文 §3、附录 A](https://arxiv.org/html/2606.27791v1) · [作者仓库](https://gitlab.com/fars-a/nll-guided-swaa-layer-selection/-/tree/b3bffdc5d03ab5ad95118dbbe3ab989c304b0aea) |
| Liu、He、Qiu，Mechanics of Long-Context Hybrid Models Part 1.1，2026 | 滑窗/全局混合、检索与继续预训练 | SWA 和线性注意力混合对外推与长上下文继续训练有不同响应；较小局部窗可妨碍训练后的长程表现 | 固定窗、位置编码、上下文和恢复预算，将差异定位到预训练轨迹参与选层这一因素。[论文](https://arxiv.org/html/2610.10114v1) · [作者发布页](https://github.com/OpenMOSS/Hybrid-Mechanics/tree/1c19814c19d06e26e18cc5e5bb5f1c596c42e87c) |
| Li 等，Distilling to Hybrid Attention Models via KL-Guided Layer Selection，2025/ICLR 2026 | 为替换层选择固定布局，观察恢复后的质量 | 用教师与候选混合模型输出间的 KL 散度指导选择，再进行蒸馏；全局层对检索重要 | 采用同轨迹早、中期的答案 NLL，在同一中期起点上进行滑窗因果语言建模，不使用额外教师。[论文](https://arxiv.org/abs/2512.20569) · [作者代码](https://github.com/fla-org/hybrid-distillation/tree/d7467e37d359ac873242d2902d23a9fd47de746b) |
| Lan 等，On-Policy Morphing into Hybrid Attention Models，2026-11 | 检验静态选层与恢复训练后效果之间的偏差 | FlashMorph2 联合优化恢复权重和布局，作者在 Qwen3 的全局/线性混合模型上报告多个检索基准的改进 | 用选层前可见的两个固定检查点、纯前向等预算估计未来价值；全过程固定布局，替换方式为滑窗。[论文](https://arxiv.org/abs/2611.24809) · [前作 FlashMorph 作者仓库](https://github.com/LanDisen/FlashMorph/tree/b9b635379380fc4774d3e54eefd2fc6f10c89ee2) |
| Yu 等，SWAA，2025/2026 | 将密集模型适配为全局/滑窗混合 | 以滑窗 prefill 搭配全局解码及保留初始 token 等设置，评估质量和效率 | 固定适用于训练和评测的逐层掩码，实测 CPU 成本；本文数值不外推到其稀疏内核。[论文](https://arxiv.org/abs/2512.10411) · [作者代码](https://github.com/yuyijiong/sliding-window-attention-adaptation/tree/06fb05591da949c9d97aac51b6653c514800ff97) |

### 引用追踪和代码核查

从 Tang 等的 §2、参考文献和附录追溯 SWAA、LightTransfer 和 KL 选层。后续的 Feng 等在 §4 明确引用 Tang 等，研究在解码时按需决定全局读取。11 月的 FlashMorph2 提供了恢复后评估的相邻研究。检索词包括 “NLL-guided full-attention layer selection checkpoints continued pretraining Pythia”、原文标题及 “hybrid layer selection post-adaptation”。所核对的一手资料中未发现同一 Pythia 轨迹双时点、等前向最近对手、同序继续训练和盲测距离留出的完整组合。文献检索难以穷尽未索引的结果。[后续引用](https://arxiv.org/html/2609.20734v1) · [LightTransfer 作者实现](https://github.com/sail-sg/LightTrans) · [FlashMorph2](https://arxiv.org/abs/2611.24809)

作者 GitLab 在上述提交提供 README、论文源与图，方法源文件确认“其余层滑窗”的设定。README 描述的训练环境及 exp/ 在该提交中未随仓库发布，.gitignore 排除了 exp/。OpenMOSS 的上述提交提供系列论文 PDF 及 README。区分作者报告的精度、独立实现的同机制对照和同条件复现。本文 recent 是适配到本题干预方向的强对照，原始 Qwen/LongMemEval 条件的数值没有在本机重跑。

### 轨迹与数据

Pythia 发布可按步数解析的同轨迹检查点，160M 模型卡列出 12 层、上下文 2,048 和 The Pile 训练来源。上游数据清单保存 160M 与 410M 两个指定步数的提交和文件摘要。PG-19 官方按书分区。The Pile 的 Gutenberg 构建代码从 PG-19 的 train 分区取书，测试书与本次继续训练书无交叉，但没有针对基座全部来源执行文本去重。[Pythia 论文](https://arxiv.org/abs/2304.01373) · [Pythia 仓库](https://github.com/EleutherAI/pythia) · [模型卡](https://huggingface.co/EleutherAI/pythia-160m) · [PG-19](https://github.com/google-deepmind/pg19) · [The Pile 构建代码](https://github.com/EleutherAI/the-pile/blob/df97f8651ae3da658b19659b3ceaa6a34b0fc014/the_pile/datasets.py)
