# Agent Trace：轨迹复用与数据管理

2026-11-30。19页投影及逐页讲稿，面向CS/DB背景，编排预算18分钟主线 / 15分钟精简路线；上级分节口述稿为15–18分钟。主讲时间待排练，问答另计。

| 交付 | 用途 |
|---|---|
| [PPTX](Agent-Trace-轨迹复用与数据管理-20261128.pptx) | 可编辑文字与形状；备注含逐页主讲、本页备问和来源 |
| [PDF](Agent-Trace-轨迹复用与数据管理-20261128.pdf) | 从PPTX实际导出的投影版 |
| [逐页讲稿](逐页讲稿.md) | 完整主讲、转场、来源和文末参数附录 |
| [来源与证据](来源与证据.md) | 页面与固定技术出处对应 |
| [验收记录](evidence/acceptance.md) | 本次自检与独立复核状态 |
| [关键事实摘录](evidence/primary-updates.md) | 作者字段、论文数字、字节计量、线程及恢复诊断 |
| [逐页预览](previews/) · [SVG](figures/) | PDF实际渲染PNG及可编辑矢量页 |
| [构建源](source/) | 内容、版式、校验器、报告图源与打包工具 |

柱条和表格由可编辑形状与文本组成；图值和条长在构建源中维护。PPTX备注含逐页主讲与本页备问，完整参数及文末附录见逐页讲稿。完整ZIP还包括上级README、主报告、分节稿及4张报告SVG。

## 证据范围

论文训练效果、本地存储测量、固定源码观察与待验证机制分别标明。存储263次中261次通过、2次达到预设内存阈值主动停止，另有211项回归通过；这些来自留存结果与日志，修订过程没有运行训练或数据库实验。

原工作区技术报告与原始日志保留在独立开发工作区。包内摘录支持理解与核对关键结论，完整原件需要原工作区。制作来源与历史覆盖范围见[溯源说明](evidence/source-conversations.md)：Antigravity（AGY）、Claude Code（CC）与Codex；版式参照VISTA v5。此前复核及本次独立终审的状态分开记录。

## 构建与内容校验：独立解包可运行

在完整ZIP解包后的`slides/`目录执行。依赖为Python、[requirements.txt](source/requirements.txt)、Docker、本机镜像`agent-trace-lo:7.3`（LibreOffice 7.3.7.2）及微软雅黑常规/粗体。镜像与字体需自行提供。字体目录默认`~/.local/share/fonts`，可设`SLIDES_LO_FONT_DIR`。

```bash
python3 -m venv /tmp/agent-trace-slides-env
/tmp/agent-trace-slides-env/bin/pip install -r source/requirements.txt
SLIDES_PYTHON=/tmp/agent-trace-slides-env/bin/python source/rebuild.sh
```

重建4张报告图、19页PPTX/SVG、PDF、PNG、逐页讲稿与来源映射。末步运行`content`模式，检查PPTX/PDF/SVG正文、PPTX与Markdown备注、附录、预算及完整交付目录内的链接；包外依赖单列可达性，其缺失不影响内容模式结果。

单独检查已有内容：

```bash
PYTHONDONTWRITEBYTECODE=1 /tmp/agent-trace-slides-env/bin/python source/verify_delivery.py --mode content
```

## 完整来源校验：需要原工作区

在原交付`slides/`目录运行，所需材料是来源表列明的独立实验工作区、关联研究报告及溯源原件。此模式在内容校验之外要求所有本地外部引用可达。HTTPS引用记录固定定位，命令不执行在线可用性检查。

```bash
PYTHONDONTWRITEBYTECODE=1 /tmp/agent-trace-slides-env/bin/python source/verify_delivery.py --mode full-sources --output evidence/source-verification.json
```

结果分别包含`content_status`、`notes_match`、`source_status`、外部依赖及错误列表。外部定位相对于slides根目录记录。独立解包时完整来源模式通常报告原件缺失，`notes_match`仍单独反映正文一致性。

## 发布快照与重新打包

`source/artifact-manifest.json`记录完整交付目录的发布快照，路径相对于上级交付根目录；它排除自身、ZIP和Python缓存。容器文件时间戳可能使重建后的字节不同，内容重建结果以本次verification与逐页检查为准。完成修订和验收后再刷新清单与ZIP：

```bash
PYTHONDONTWRITEBYTECODE=1 /tmp/agent-trace-slides-env/bin/python source/refresh_package.py
PYTHONDONTWRITEBYTECODE=1 /tmp/agent-trace-slides-env/bin/python source/refresh_package.py --check
```

回归检查在指定可写临时目录内复制交付并注入错误，检查包外缺失、同包主报告缺失、包内缺链、备注/正文变化、附录过期与预算漂移：

```bash
PYTHONDONTWRITEBYTECODE=1 /tmp/agent-trace-slides-env/bin/python source/test_verify_delivery.py --work /tmp --output /tmp/verify-regression.json
```
