# 来源、许可与发布范围

| 材料 | 条款和归属 | 仓库交付方式 |
|---|---|---|
| 本项目原创 Python、Lean、协议、指标与生成的检索题清单 | MIT，署名梁家聪（Jiacong Liang）及 Global Layers Study contributors | 随库提供源文件与证据 |
| 终审双语论文、TeX 表达和自制图 | CC BY 4.0，署名梁家聪。既有稿保留此前授权 | [许可范围及全文](LICENSES/README.md) |
| Pythia-160M、410M checkpoint 与配套分词器 | EleutherAI 模型卡标注 Apache-2.0。再分发模型时应随附上游许可证及适用声明 | 只提交仓库、不可变修订、文件大小和摘要。按需获取，不提交权重和 tokenizer。[160M](https://huggingface.co/EleutherAI/pythia-160m) · [410M](https://huggingface.co/EleutherAI/pythia-410m) |
| PG-19 | DeepMind 仓库及数据集元数据标注 Apache-2.0。图书来自 Project Gutenberg；具体文本在美国以外的版权状况可能不同 | 仓库交付书号、官方分区、对象代次、摘要和 token 区间。获取脚本直接下载官方文本。[PG-19](https://github.com/google-deepmind/pg19) · [Project Gutenberg 使用说明](https://www.gutenberg.org/policy/permission.html) |
| 迁移配置的 WikiText-2 raw | Salesforce 数据卡正文列 CC BY-SA 4.0，其源文本来自 Wikipedia；沿用上游元数据与署名要求 | 锁定测试 parquet 文件、提交及摘要，程序按文章取片段。源码树不含文章文本。[数据卡](https://huggingface.co/datasets/Salesforce/wikitext) |
| PyTorch、Transformers、Lean 与其他依赖 | 各项目沿用自身许可，安装包内含通知 | 仅提交版本清单和获取方法，.venv/、工具链缓存均在 Git 之外 |
| 引用论文、第三方实验代码 | 权利归各原作者，参见相应论文和仓库许可 | 列出来源与核查版本。独立实现未复制作者实验脚本 |

发布清单由 `git ls-files` 和 SHA-256 清单对照核查。逐题日志中的候选 ID、文档 ID、位置及摘要可联结到上游。书正文和模型权重由脚本下载，仓库含获取地址与校验值。
