# Agent Trace 后训练数据管理：ExGRPO 持久化存储定量实测与 Microsoft Agent Lightning 调研

整理日期：2026-11-30。19页投影与逐页稿的编排预算为 **18 分钟主线 / 15 分钟精简路线**；分节口述稿计划 **15–18 分钟**，问答另计。

| 文件 | 用途 |
|---|---|
| [19页 slides 与独立配套讲稿](slides/README.md) | 18/15分钟路线；PPTX、PDF、SVG、逐页讲稿及备问、关键事实摘录与来源 |
| [展示主报告](report.md) | 可独立阅读的完整汇报正文，覆盖 RL/GRPO/ExGRPO 原理、WSL 与鲲鹏 ARM 大规模及 PG 16.14 实测、恢复执行计划修复、Agent Lightning 两代剖析与三方案存储实证 |
| [分节口述讲稿](speaker-notes.md) | 按 15–18 分钟计划节奏组织的逐节口述文本、切页提示、补充解释与备问 Q&A |
| [figures/](figures/) | 4 张汇报专用精简大字号中文矢量图（负载差异、规模与检查点、读优化与代价、缓存压力与并发） |

## 关联调研入口

- **Microsoft Agent Lightning 调研**：[调研笔记](../agent-lightning-study-20261127/research-notes.md) · [晨会简报](../agent-lightning-study-20261127/morning-briefing.md)
- **Rollout 复用调研**：[研究报告](../rollout-reuse-study-20261123/report.md) · [晨会口述](../rollout-reuse-study-20261123/morning-briefing.md)
- **Agent 轨迹数据管理简报**：[round5-trace-management-20261120](../round5-trace-management-20261120/briefing.md)

## 完整交付包

[下载ZIP](Agent-Trace-轨迹复用与数据管理-20261128-交付包.zip)包含本README、主报告、分节稿、4张报告SVG以及slides全部文件。内容重建、完整来源校验与发布快照说明见[构建说明](slides/README.md)。Astra6.2已完成全量审查；发布验收状态见slides/evidence/acceptance.md。
