# Agent Trace 后训练数据管理：ExGRPO 定量边界与 Microsoft Agent Lightning 调研

Agent Trace 组 · 2026-11-28 · 组内汇报展示报告

## 摘要

本报告从数据库与数据管理视角分析 Agent 后训练中长多轮执行轨迹（Trace）的存储与消费问题。前半部分以 ExGRPO 历史轨迹复用为案例，通过覆盖内存、全池 pickle 与真实 PostgreSQL 17.6 的 263 次独立子进程存储基准（自动化回归 211 项通过）及鲲鹏 ARM 校准，刻画短文本与长多轮轨迹的负载差异、主机内存与全池检查点停顿边界、PostgreSQL 客户端解耦与读写代价特征及恢复瓶颈根因；后半部分基于 Microsoft Agent Lightning 多版本固定提交的关键源码核验，结合 TransferQueue 与 ExGRPO 的横向定位，提出面向跨运行、跨范式消费的持久化通用 Agent Trace 管理层设计问题与双强基线验证方案。

---

## 1. 数据负载量级：短数学 vs 长多轮 Agent Trace

评估经验池需区分静态题库规模（$N_{\text{dataset}}$）、单步工作集与训练期活跃池（$N_{\text{active}} \times R \times \bar{s}$）。

| 负载维度 | 短数学推理 RL（参考：OpenR1-Math-45k） | 真实多轮编码 Agent Trace（参考：SWE-smith / Agentic RL） |
|---|---|---|
| **静态题库规模 $N_{\text{dataset}}$** | 7.5K–45K 题 | 1.8K–6K（Agent Lightning v1.0 SWE-bench 样本）至数万级合成任务 |
| **长度与单条原始载荷 $\bar{s}$** | `1K` tokens 约 `16 KiB/条` | 冻结 512 语料中位 22 轮、p90 44 轮；保留完整真实文本，合成张量 `16K` 预算约 `293–295 KiB`（`18.4×`），`64K` 预算约 `434 KiB`（`27.1×`） |
| **单步工作集（$B=128, \rho=0.50$）** | $R=4$ 约 `4 MiB/step` | $R=4, 16\text{K}$ 约 `100.5 MiB/step`；$R=12$ 增至 `303.9 MiB/step`；$64\text{K}, R=4$ 增至 `134.3 MiB/step` |
| **训练期经验池规模** | 45K 题 × `2–4` 条条件估算 `1.4–2.8 GiB` | 实测：24,000 条（`16K`）原始 `6.71 GiB`；ARM 40,000 条原始 `11.19 GiB`、稳态 RSS `15.93 GiB`。条件推算：7–10 万条（`434 KiB/条`）双份驻留约 `84–120 GiB` |

![E1 短数学与真实 SWE-smith 长轨迹对比](figures/e1_workload_short_vs_swesmith.svg)

图 1：相同 `N_active=400, R=4` 规模下，真实 SWE-smith 文本负载相对短数学将三段原始载荷放大 `18.4×`，`memory`/`postgres` 热缓存 64 MiB 客户端 LRU 命中率由 `100.0%` 降至 `6.7%`。

---

## 2. ExGRPO 核心参数与读写矛盾

ExGRPO 的核心读写矛盾在于：每道经验题最终仅向 GRPO 组复用 **1 条** 历史轨迹，但为按当前策略熵择优，算法需拉取该题全部 **$R$ 条** 历史候选。在论文批配方 `B=128, K=8, ρ=0.50` 下，每步抽取 `64` 道经验题，复用槽位占总生成槽位（`1,024`）的 `6.25%`，单步读取量为 `64 × R` 条，产生 $R$ 倍读放大。

| 参数 | 所属层次 | 含义 | 实验取值（E1–E4 / 路径 A / ARM 校准） |
|---|---|---|---|
| $B, K, \rho$ | 算法消费 | 批题量、GRPO 组大小、经验题比例 | `B ∈ {32, 64, 128}`、`K = 8`、`ρ ∈ {0.25, 0.50, 0.75}`（论文默认 `128 / 8 / 0.50`） |
| $N_{\text{active}}, R, L$ | 池状态与负载构造 | 活跃题数、单题历史数、合成张量元素上限 | `N_active`: `50 → 6,000`（ARM 至 `10,000`）；`R ∈ {1, 4, 12}`；`L ∈ {1K, 16K, 32K, 64K}` |
| $C, P$ | 后端与并发 | 客户端字节有界 LRU 上限、并发写入生产者数 | `C ∈ {16, 64, 256} MiB`；`P ∈ {1, 4}` |

*注：本轮评测三类后端——同契约全内存全池序列化模拟基线 `legacy_pickle`、有界缓存参考后端 `memory` 与事务 PostgreSQL 17.6 后端 `postgres`；规模梯度循环复用冻结 512 条真实文本并附加唯一标识与确定性合成张量，聚焦存储容量与访问开销。*

---

## 3. ExGRPO 定量边界实测与 ARM 校准

### 3.1 大梯度容量、客户端内存解耦与时点保存（P2 + ARM 校准）

![P2 大梯度规模扩张、8 GiB 软件守卫与恢复耗时](figures/pa2_scale_oom_and_restore.svg)

图 2：`B=128, ρ=0.50, R=4` 下，全内存模拟基线在 `20,032` 条触发 8 GiB 进程内软件守卫止停；PG 完成全部 `24,000` 条（原始载荷 `6.71 GiB`，关系总大小 `4.28 GiB`，TOAST 占约 `97.7%`），客户端驱动峰值 RSS 维持在 `0.24 GiB`（不含 PG 服务端与 OS 页缓存）。

| 平台与规模 `(N_active, R)` | 原始载荷 (GiB) | 后端 | 驱动稳态/峰值 RSS (GiB) | Checkpoint 保存耗时 | 写出规模 / 代理量 | 恢复耗时 |
|---|---:|---|---:|---:|---:|---:|
| WSL `(4000, 4)` (16k) | 4.48 | `legacy_pickle` | 11.38\* | 10.87 s | 6,314.5 MiB | 11.82 s |
| WSL `(4000, 4)` (16k) | 4.48 | `pg_pooled_batch` | **0.237** | **58.9 ms**（`184.5×`） | **1.29 MiB**（约 `4,900×`） | 10.35 s |
| WSL `(6000, 4)` (24k) | 6.71 | `pg_pooled_batch` | **0.236** | **84.2 ms** | **1.59 MiB** | 22.74 s |
| 鲲鹏 ARM `(4000, 4)` (16k) | 4.48 | 同构全池 pickle | 6.51（稳态，`1.45×`） | 40.48 s | 6,312.4 MiB（与 WSL 差 `0.03%`） | 6.25 s |
| 鲲鹏 ARM `(10000, 4)` (40k) | 11.19 | 同构全池 pickle | **15.93**（稳态，`1.42×`） | **115.80 s** | **15.41 GiB** | 16.40 s |

*\*注：WSL `legacy_pickle` 峰值含同进程加载双份驻留；PG 轨迹在日常提交阶段已持续持久化，保存对比衡量检查点时点增量。在鲲鹏 ARM 服务器与 WSL 的 256 条单步解码微基准中，ARM 校验耗时为 WSL 的 `0.37×`、`struct.unpack` 为 `1.45×`，表明不同操作呈现反向分化，跨架构端到端延迟需实地部署测量。*

### 3.2 PG 读路径优化消融与真实代价（P1 / E3）

![P1 优化消融与单步读取分段耗时](figures/pa1_opt_ablation_and_breakdown.svg)

图 3：`B=128, ρ=0.50` 下的四档读路径消融与客户端各段耗时分布。

| 场景 `(B, R)` | 模式 | 读取 `fetch p50` (ms) | 相对 `pg_baseline` | 每步 SQL 数 | 主要结论 |
|---|---|---:|---:|---:|---|
| `(128, 4)` | `memory` | **25.4** | 153.1× | — | 内存参考基线 |
| `(128, 4)` | `pg_baseline` | 3,891.9 | 1.00× | 193 | 建连 `1.31 s` + 元数据 `0.38 s` + 取行 `0.75 s` + 解码校验 `1.37 s` |
| `(128, 4)` | `pg_pooled` | 2,201.6 | 1.77× | 193 | 线程本地连接复用，建连降至 `1.4 ms` |
| `(128, 4)` | `pg_pooled_batch` | **1,861.1** | **2.09×** | **6** | 语义等价最优；仍慢于内存约 `73×`，剩余耗时集中于取行与解码校验 |
| `(128, 4)` | `pg_indexed_1ofR`\* | **442.6** | **8.79×** | **3** | 仅取首条的乐观参考（改变选择语义）；`R=12` 由 `7,859.9 ms` 降至 `446.9 ms`（`17.59×`） |

*\*注：`pg_indexed_1ofR` 跳过全候选熵重算，用于量化削减 $R$ 路载荷读取的潜力。P4 将张量预算提高至 `64K` 时，同池原始载荷增加 `47.3%`（`460.6 → 678.5 MiB`），`pg_pooled_batch` 读取升至 `2,576.3 ms`。*

### 3.3 受限内存缓存压力、恢复根因与并发摄入（P3 / E4）

![P3 512 MiB 受限容器缓存压力与 P4 张量长度预算梯度](figures/pa3_cold_disk_cliff_and_ctx.svg)

图 4：左图为 `512 MiB` 限额 PG 容器（`shared_buffers=128MB`）下关系数据达到内存 `8.60×` 时的缓冲命中率与读取延迟；右图为 `16K→64K` 张量预算梯度。

- **受限容器缓存压力（P3）**：关系总大小增至 `4.30 GiB`（容器限额 `8.60×`）时，`pg_pooled_batch` 的 PG `shared_buffers` TOAST 命中率由 `83.4%` 降至 `27.2%`（零 worker OOM），本机 NVMe 串行读中位耗时由 `1,809.4` 增至 `2,111.8 ms`（`+16.7%`）；`1/R` 乐观参考将窗口缓冲未命中读块减少 `74.4%`。
- **恢复瓶颈根因定位（P2 / E4）**：对 `N_active=6,000` 库执行回滚式 `EXPLAIN (ANALYZE, BUFFERS)` 定位了 `22.7 s` 超线性耗时的主因：`INSERT question_state` 仅 `128.3 ms`、`INSERT memberships`（24,000 行）仅 `1,118.6 ms`，而随后的 `UPDATE question_state SET next_member_seq` 耗 **`28,946.5 ms`**——同事务新建 `run_id` 无统计信息，优化器错估两侧为 `rows=1` 并选中未物化的 $O(N^2)$ 嵌套循环（子查询重复执行 `6,000` 次）。显式物化子查询即可消除；在 E4 `N_active=1,000` 上，PG 恢复进程峰值 RSS 仅 `95.8 MiB`（模拟基线 `1,632.8 MiB`），恢复加未优化首读 32 题合计 `3.26 s`（模拟基线 `2.68 s`）。
- **并发幂等写入（E4）**：4 核 PG 容器在 `10%` 幂等重试与 `2%` 冲突注入下，`P=1 → P=4` 有效组吞吐由 `4.50` 升至 **`11.60 groups/s`（`2.58×`）**，`0` 失败、`0` 损坏。

![E4 Checkpoint 写代理量、恢复内存与并发探针](figures/e4_checkpoint_rto_and_concurrency.svg)

图 5：E4 检查点时点写代理量、独立恢复内存与 4 生产者并发写入吞吐。

---

## 4. Microsoft Agent Lightning 深度调研（DB 视角）

本组核验了 `arXiv:2508.03680v1` 原论文、`arXiv:2608.17528` 公开摘要、官方文档及 `microsoft/agent-lightning` 四个固定提交（`v0.2.2` `289c9ca2`、`v0.3.0` `3b5d7338`、`v1.0.3` `cbc56e41`、`main` `2070bad5`）的关键存储与训练适配模块。

### 4.1 解耦目标与三代版本演进

Agent Lightning 通过 OpenAI 兼容代理低侵入接入既有 Agent（LangChain、AutoGen、OpenHands 等），直接捕获 `token_ids`、`log_probs` 与奖励，降低框架迁移成本、train-serve skew 与 retokenization drift。

```mermaid
flowchart LR
    subgraph V03["v0.3.0（多范式数据中枢）"]
        direction LR
        R0["Runner / Worker<br/>既有 Agent + Proxy / OTel"]
        S0["LightningStore<br/>InMemory / MongoDB（7 集合）"]
        A0["Adapter + Algorithm<br/>RL（verl）/ APO / SFT"]
        R0 -->|"出队 / add_span"| S0
        S0 -->|"query_spans"| A0
        A0 -->|"入队 / 更新资源"| S0
    end

    subgraph V10["v1.0（轻量 Harnessed RL）"]
        direction LR
        C1["Rollout Controller<br/>Local / 原生 K8s Jobs"]
        G1["API Gateway<br/>OpenAI 反代 + 18 行内存 store.py"]
        T1["Customized Trainer（verl）<br/>transition / 严格前缀 trajectory<br/>共享 GPU pause / drain"]
        C1 -->|"状态收敛"| G1
        T1 -->|"创建任务 / 拉取事件"| G1
        T1 -->|"诊断归档（<=24 条/步）"| W1["W&B jsonl.zip"]
    end
```

### 4.2 存储层源码实况与横向定位

- **`v0.2.2` / `v0.3.0` 实况**：`sqlite.py` 仅为 72 字节 `# TODO` 占位文件，实际交付内存与 `MongoLightningStore`。Mongo 后端将 `rollouts`、`attempts`、`spans`、`resources`、`workers`、`rollout_queue`、`span_sequence_ids` 7 个逻辑集合同库混布，静态源码存在附加索引缺少 `partition_id` 前缀（`resources`/`workers` 存在扁平列表传参缺陷）、`atomic()` 本身不开事务（仅 `execute(commit=True)` 开启副本集事务）、队列追加 `consumed=True` 与 10 秒轮询、以及入口防抖惰性 Watchdog 等边界。
- **`v1.0` 实况**：核心代码收缩至约 3,500 行 Python，`server/store.py` 为 18 行单线程无锁内存字典（进程退出即丢失），W&B 导出每步上限 24 条且仅留末轮解码文本（轻量诊断归档）。

| 系统 | 核心定位 | 已核查物理存储形态 | 待统一覆盖的治理需求 |
|---|---|---|---|
| **Agent Lightning**（`v0.3` / `v1.0`） | 执行与训练边界解耦 | `v0.3` 内存/MongoDB；`v1.0` 18 行内存字典 + W&B 诊断归档 | 控制面与大载荷解耦、长期归档、多维版本血缘 |
| **ExGRPO**（含本组 PG 实测） | 算法内经验分桶与挑选 | 进程内存 + checkpoint / 本组 PG 事务持久化 | 跨范式共享消费、迟到重评与跨策略血缘 |
| **TransferQueue**（`verl` V1 / Dressage） | 单次训练热路径大张量流转 | 分布式 CPU 存储 + 可选临时本地 SSD offload | 跨运行长期持久化、组合检索与不可变快照 |

---

## 5. 下一步：持久化通用 Agent Trace 管理层验证计划

建议收束 ExGRPO 单案例，转向与在线轻量协调层解耦的**持久化通用 Agent Trace 管理层**，按两步完成可证伪的工程验证：

1. **真实操作账本计量**：在真实长程多轮 Coding 与 SQL 轨迹上，统计单次模型调用的读写放大、多轮公共前缀重复率、元数据与行为张量体积占比及故障窗口特征。
2. **核心机制与双强基线公平对比**：
   - **原型设计**：不可变输入/token 块前缀分块去重与冷热列分离（`log_probs` 与 `routed_experts` 绑定策略权重和采样配置独立存储，奖励绑定执行对象、评分器与评分版本独立记录）；显式耐久性 ACK、本地 WAL/outbox、对象先写后发引用与孤儿回收、attempt fencing 与消费游标—检查点联合恢复协议；多维版本血缘与迟到重评分不可变快照。
   - **强基线对照**：在同等耐久性确认语义、字段完整性、查询语义与资源预算下，对比**合理复合索引且开启投影/关闭冗余计数的 MongoDB 强基线**与**对象存储/Parquet + 元数据目录**，统一评测 P95/P99 延迟、序列化与网络开销、GPU 等待时间以及崩溃后的丢失量与重复量。

---

## 6. 关联文档与产物索引

- **汇报口述讲稿与备问**：[speaker-notes.md](speaker-notes.md)
- **Microsoft Agent Lightning 完整源码调研笔记**：[agent-lightning-research-notes.md](agent-lightning-research-notes.md)
- **前期专题调研（内部研究仓）**：Rollout 复用研究报告（`rollout-reuse-study-20261123`）、Agent 轨迹数据管理简报（`round5-trace-management-20261120`）
- **ExGRPO 基准明细**：存储实现、211 项回归与 263 次原始基准产物保留于 `exgrpo-pg-20261124` 独立开发分支（含 E1–E4 与路径 A P1–P4 完整报告及原始 JSON）。
