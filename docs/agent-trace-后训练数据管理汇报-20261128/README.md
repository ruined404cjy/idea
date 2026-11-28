# Agent Trace 后训练数据管理：ExGRPO 持久化存储定量实测与 Microsoft Agent Lightning 调研

整理日期：2026-11-28。23页投影与逐页稿的编排预算为 **15–20 分钟**；分节口述稿计划 **15–18 分钟**（前半部分 ExGRPO 持久化存储实测与鲲鹏 ARM 校准约 11 分钟，后半部分 Microsoft Agent Lightning 源码核验与通用 Trace 管理切入点约 5 分钟），问答另计。

| 文件 | 用途 |
|---|---|
| [23页 slides 与独立配套讲稿](slides/README.md) | 15–20分钟；PPTX、PDF、SVG、完整句讲稿及备问、关键事实摘录与来源 |
| [展示主报告](report.md) | 可独立阅读的完整汇报正文，覆盖背景、参数体系、覆盖内存/全池 pickle/PostgreSQL 三类后端的 263 次存储基准、鲲鹏 ARM 跨架构校准、Agent Lightning 源码核验与下一步验证计划 |
| [分节口述讲稿](speaker-notes.md) | 按 15–18 分钟计划节奏组织的逐节口述文本、切页提示、补充解释与备问 Q&A |
| [figures/](figures/) | 4 张汇报专用精简大字号中文矢量图（负载差异、规模与检查点、读优化与代价、缓存压力与并发） |

## 关联调研入口

- **Microsoft Agent Lightning 调研**：[调研笔记](agent-lightning-research-notes.md)
- **Rollout 复用调研**：研究报告（内部工作区专题文档） · 晨会口述（内部工作区专题文档）
- **Agent 轨迹数据管理简报**：round5-trace-management-20261120（内部工作区专题文档）

## 完整交付包

[下载ZIP](Agent-Trace-轨迹复用与数据管理-20261128-交付包.zip)包含本README、主报告、分节稿、4张报告SVG以及slides全部文件。内容重建、完整来源校验与发布快照说明见[构建说明](slides/README.md)。Astra6.2已完成全量审查；发布验收状态见slides/evidence/acceptance.md。
