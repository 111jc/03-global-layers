# 第 03 题发布回执

核查日期 2026-12-03，北京时间。科学终审通过。GitHub Release 与 Zenodo 正式记录均已公开。两站 ZIP 已下载并通过逐文件核验，Zenodo ZIP 已在干净目录解压复核。

| 项目 | 记录 |
|---|---|
| 成果与署名 | *Choosing Global Attention Layers from Early Checkpoints: A Paired Pythia-160M Pilot* · 梁家聪（Jiacong Liang） |
| 版本标签 | `v1.0.0` |
| 通过终审的 Git 提交 | `30f4a5224b9f8c53ea5700f3dd07f9eb7d8bbf7d` |
| 已核验归档 | Zenodo 上的 `03-global-layers-v1.0.0-reproducibility.zip` 与本地版本包字节相同，共 153 个文件。SHA-256 `34bf8987f585dbff0d98a177b4775aeb58454eb1fceca3599c57c19ac2292b08` |
| 发布清单摘要 | 标签内 `evidence/SHA256SUMS` 的 SHA-256 为 `db4ddf3a408331ca5d31c794c47bcb1b2d571dc66ea13524d4298d059c52a63a` |
| 中文 PDF | [paper/ieee/zh.pdf](paper/ieee/zh.pdf) · `661b7f201a391d9477fb5aea8d1c1d25ab36cd7e20d0bb3aab14bfe7972c050e` |
| English PDF | [paper/ieee/en.pdf](paper/ieee/en.pdf) · `c2c8091af1fcd70f1f5ec570130a681efcfecdfe11a8528b358fef8a42f853f0` |
| GitHub | [仓库](https://github.com/111jc/03-global-layers) · [公开 Release v1.0.0](https://github.com/111jc/03-global-layers/releases/tag/v1.0.0) · [发布提交](https://github.com/111jc/03-global-layers/commit/30f4a5224b9f8c53ea5700f3dd07f9eb7d8bbf7d)。发布于北京时间 2026-12-03 16:50:06。公开 Release 说明链接两份 PDF 与 Zenodo 版本 DOI |
| Zenodo 正式站 | [公开软件记录 #24773892](https://zenodo.org/records/24773892)。版本 1.0.0，2026-12-03，Creator 为 Liang, Jiacong，软件许可 MIT。本次使用手动归档 |
| 复现包本版本 DOI | [10.5281/zenodo.24773892](https://doi.org/10.5281/zenodo.24773892)，已打开并确认解析至该公开记录。后续版本使用同一[概念记录](https://doi.org/10.5281/zenodo.24773891) |
| Zenodo 下载核验 | [公开 ZIP](https://zenodo.org/records/24773892/files/03-global-layers-v1.0.0-reproducibility.zip?download=1) · [逐文件核验清单](evidence/release/zenodo-member-check.json)。独立解压后校验和、数据划分及原指标复算通过 |
| GitHub 下载核验 | [源码 ZIP](https://github.com/111jc/03-global-layers/archive/refs/tags/v1.0.0.zip) · [逐文件核验回执](evidence/release/github-public-check.json)。ZIP 容器 SHA-256 为 `88f5757a8c3a82695ce42cf574fb9aa755c68d6b5fc5df778d829ac7fda086f3`。两站容器分别打包，内部 153 个文件与受审源码树逐字节匹配 |

在主机上执行 `python reproduce.py --verify evidence/SHA256SUMS` 或从标签源树运行 `python scripts/verify_archive.py <下载的 ZIP> v1.0.0`。后者遍历解压后的每一项，检查成员集合、逐文件 SHA-256、两份 PDF、论文源和复现入口。[终审报告](AUDIT.md)

GitHub 新建仓库遇到暂时的次级限流，因此本版本先走 Zenodo 手动归档。首次传输发生 HTTP 504，重用同一草稿后传输成功。提交随后公开到了 GitHub。本地标签在公开后保留为受审源码树。此回执为发布后的追踪记录。Zenodo 对象为复现软件包，双语 PDF 为同一研究报告的两个语言版本。
