# Stage L1：Microsoft Agent Lightning 静态源码与论文盲区补齐报告

日期：2026-11-29  
核验提交：`microsoft/agent-lightning` `v0.3.0`（`3b5d7338`）、`main`（`2070bad5`，`v1.0`）、历史分支 git log，以及 `arXiv:2608.17528v1` 全文 HTML。  
目的：闭合 `research-notes.md` §1 核验矩阵中显式保留的全部未审计边界（对应 slides 数据槽位 S5）。

---

## 1. `v1.0`（`main` `2070bad5`）API Gateway 内存、并发、崩溃与载荷边界

1. **内存存储与清理/驱逐边界**
   - `agentlightning/server/store.py:L3-L18` 定义四个模块级容器：`_rollouts`、`_events`、`_models`、`_terminal_order`，声明单事件循环线程无锁直接变更。
   - **Gateway 侧无容量上限、无 TTL、无 LRU 驱逐**（`store.py:L13-L18`、`routes/rollouts.py:L125-L171`；`RolloutConfig.timeout_seconds` 仅作 Controller 配置，非内存保留期，`schemas.py:L118-L123`）。
   - **VERL 拉取后执行 best-effort 删除，但终态索引永不回收**：`verl/agl_rollout_manager.py:L557-L591` 与 `L652-L682` 在同步/异步消费完成后调用 `DELETE /api/rollouts/{id}`，但 `_delete_rollout()` 捕获异常后仅打印（`L322-L327`）；Gateway 的 `DELETE` 仅对 `_rollouts` 与 `_events` 执行 `pop`，**不删除 `_terminal_order` 中的 ID**（`routes/rollouts.py:L210-L220`），导致 `_terminal_order` 随终态 rollout 持续增长；异步未完成组作为 carry-over 保留，删除失败的 rollout 及其事件继续常驻内存。

2. **并发事件归属与无 Fencing 边界**
   - 请求归属来自 URL 路径 `(rollout_id, attempt_id)`，透传至 forwarding task 与 `record_event()`（`routes/proxy.py:L37-L40, L78-L89`、`server/proxy.py:L158-L169, L260-L278`、`routes/events.py:L234-L237`）。
   - **无 attempt 合法性校验与状态机 fencing**：`record_event()` 与 proxy 入口仅检查 `rollout_id` 存在于 `_rollouts`（`routes/events.py:L46-L66`、`routes/proxy.py:L47-L49`），不核对 `attempt_id == last_attempt_id`，也不拒绝已进入终态（`SUCCEEDED`/`FAILED`）的 rollout 继续转发代理请求或追加事件。`PATCH /api/rollouts/{id}` 递增 `version` 但无 `expected_version` 比较（`routes/rollouts.py:L182-L213`、`schemas.py:L158-L174`）。
   - 查询接口 `GET /api/rollouts/{id}/events` 仅返回 `last_attempt_id`（为空时默认 `"0"`）对应桶（`routes/events.py:L69-L84`），切换 `last_attempt_id` 不删除旧桶，旧 attempt 的滞后回包仍写入旧桶并驻留内存。

3. **进程崩溃、持久化与 `pause/drain` 语义**
   - **无 WAL、无快照、无重启恢复**：`server/app.py:L66-L77` 与 `server/__main__.py:L14-L23` 以单 Uvicorn worker 启动，lifespan 仅初始化 pause 状态、router 与 HTTP client，进程崩溃或重启后全部内存状态丢失。
   - `POST /proxy/pause` 立即置位并返回当前 `inflight`，对后续进入 `forward_request()` 的请求返回 `429`（含 `Retry-After`、`X-Agl-Paused: true`），不取消在途请求（`routes/proxy.py:L108-L133`、`server/proxy.py:L130-L141`）；`inflight` 在 `forward_request()` 入口加一、`finally` 减一（`server/proxy.py:L130-L173`）。
   - **VERL drain 为客户端无超时轮询**：Trainer 先 `POST /proxy/pause`，再每 `0.25s` 轮询 `GET /proxy/state` 直至 `inflight <= 0`，循环无总体 drain deadline（`verl/trainer.py:L167-L193`）。

4. **大载荷驻留与请求体限制**
   - `model_request` 事件**整份保存改写后的完整 `request` 字典与解析后的完整 JSON `response`**（包含全部历史 `messages` 文本、内嵌多模态 `image_url.url`、token IDs、logprobs 及元字段），而非仅存 token 三元组（`server/proxy.py:L73-L107, L153-L169, L247-L278`、`verl/agl_rollout_manager.py:L146-L166`）。
   - **Gateway 层无单请求字节上限或截断**：`routes/proxy.py:L60-L67` 全量 `await request.body()` 解析；`schemas.py:L13-L33` 事件 `data` 为无界字典。唯一存储端载荷削减是当新事件携带 `routed_experts` 且扩展前序 prompt 时，移除最近一条旧事件的顶层 `routed_experts` 字段，但仍保留旧事件的完整 `request`/`response`（`routes/events.py:L24-L43`）。

---

## 2. `v0.3.0`（`3b5d7338`）Store 调用链放大、Adapter 消费与索引缺陷复核

### 2.1 `MongoLightningStore` 核心操作账本

全仓零 `projection=` 传参（`collection/mongo.py:L487, L492, L537`）；所有 `find` 均先执行一次 `count_documents` 再 `find`（`mongo.py:L487-L492`），且默认 `limit=-1` 拉回全量全字段文档；`atomic()` 不开启 Mongo 事务，仅 `execute(commit=True)` 开启副本集事务（`mongo.py:L1282-L1336`）。

| Store 方法 | 稳态 Mongo 集合操作数 | 触碰集合 | 副本集事务 | 全文档读取 | 关键代码证据 |
|---|---|---|---|---|---|
| `enqueue_rollout` | **3**（`find_one` + 2×`insert_many`） | `resources`, `rollout_queue`, `rollouts` | 1 | 是 | `collection_based.py:L461-L532` |
| `dequeue_rollout`（命中） | **7**（FAU + `find_one` + `count`+`find` + `insert_many` + 2×FAU） | `rollout_queue`, `rollouts`, `attempts`, `workers` | 1 | 是（为算 `sequence_id` 拉全量 attempts） | `collection_based.py:L569-L667` |
| `add_span` / `add_otel_span` | **8–9**（`chmax/inc` FAU + 2×`find_one` + `insert_many` + 事务内 2×`find_one` + 2–3×FAU） | `span_sequence_ids`, `rollouts`, `attempts`, `spans` | 1（heartbeat） | 是 | `collection_based.py:L1034-L1235` |
| `update_attempt` | **4–6**（含整文档 `find_one_and_replace`；requeue 时 +2） | `rollouts`, `attempts`, `workers`（+`rollout_queue`） | 1 | 是（整文档替换） | `collection_based.py:L1415-L1625`, `mongo.py:L595-L602` |
| `query_spans` | **2–3**（可选 latest `find_one` + `count` + `find`） | `attempts`, `spans` | 0 | **是，无投影、`limit=-1`** | `collection_based.py:L1311-L1382` |
| `query_rollouts` | **4**（2×`count` + 2×`find`） | `rollouts`, `attempts` | 0 | 是 | `collection_based.py:L760-L823`, `store/mongo.py:L142-L165` |
| `wait_for_rollouts`（Mongo） | 每轮 **2**（`count`+`find`，间隔 ≤10s） | `rollouts` | 0 | 是 | `store/mongo.py:L94-L140` |
| Watchdog 扫描 | 命中扫描 1 TX：`2×(count+find)` + 候选更新 | `rollouts`, `attempts`（+`queue`/`workers`） | 1 | 是（默认 10s 冷却；`timeout`/`unresponsive` 默认 `None`） | `collection_based.py:L180-L208, L1675-L1756`, `types/core.py:L164-L167` |

### 2.2 Adapter 调用链与全量 Span 依赖

- 三类适配器（`TracerTraceToTriplet`、`LlmProxyTraceToTriplet`、`TraceToMessages`）均直接消费全量 `query_spans(...)` 返回的完整 `Span` 列表（`fast.py:L142-L143`、`verl/daemon.py:L632-L639`、`apo.py:L407-L408`），无法做服务端投影裁剪。
- `TracerTraceToTriplet` 在 `TraceTree.from_spans()` + `repair_hierarchy()` 中存在 $O(N^2)$ 层级修复（`triplet.py:L478-L520`），且仅当 `logprobs.content` 为 JSON 字符串时解析，若已是列表则静默跳过（`triplet.py:L688-L691`）。
- `TraceToMessages` 对每条 Span 线性再扫全量列表匹配 `parent_id == span.span_id`，复杂度 $O(N^2)$ 且全量复制 `span.attributes`（`messages.py:L211-L268`）。
- `apo.py:L407` 调用 `query_spans` 未传 `attempt_id`，跨重试 attempt 混入同一棵树易触发 `virtual-root` 合并错配（`triplet.py:L290-L309`）。

### 2.3 索引参数形状缺陷精确路径（静态复核，待 L2-1 运行时实证）

- `MongoLightningCollections.__init__` 对 `resources` 传入 `extra_indexes=["update_time"]`（`collection/mongo.py:L1155`），对 `workers` 传入 `extra_indexes=["status"]`（`L1169`），相比 `rollouts`（`[["status"]]`）少一层嵌套。
- `MongoBasedCollection.__init__`（`L356`）执行 `self._extra_indexes = [list(index) for index in extra_indexes]`，将 `"update_time"` 转为单列表 `['u','p','d','a','t','e','_','t','i','m','e']`（11 个单字符，含重复 `t`、`e`），将 `"status"` 转为 `['s','t','a','t','u','s']`（6 个单字符，含重复 `s`、`t`）。
- `_ensure_collection()`（`L235-L245`）执行 `create_index(index, name=f"idx_{'_'.join(index)}")`，向 PyMongo 传入单字符复合键列表及名称 `idx_u_p_d_a_t_e___t_i_m_e` 与 `idx_s_t_a_t_u_s`，实际落地索引形态与是否触发 `OperationFailure` 静默吞错将在 **L2-1** 用真实 MongoDB 7 `getIndexes()` 实证。

---

## 3. SQLite 历史提交核查与 `arXiv:2608.17528v1` 全文核查

1. **SQLite 历史中间提交核查（`git log --all --stat -- '*sqlite*'`）**：
   - 2025-10 至 2025-11 期间，远端未合并实验分支曾存在两版原型：
     - `origin/codex/implement-sqlitelightningstore-parallel-to-inmemorylightning`（`df0eb301` → `2dac228c`，`agentlightning/store/sqlite.py` 约 1,519 行）；
     - SQLAlchemy 版 `SqlLightningStore` 分支（`47b0a4e4` → `6131c1f7` → `5fc8ee0b`，`agentlightning/store/database/sqlite.py` 约 642 行，提交记录注明“not all tests passed”与“break the big transaction inside timeout healthy checking”）。
   - **上述两版均未合并入 `v0.2.2`、`v0.3.0` 或 `main`**：主干与发布标签中 `agentlightning/store/sqlite.py` 始终保持 3 行 72 字节占位文件，直至 `f033bb2c`（2026-08-12，`chore: remove legacy implementation and documentation`）随 legacy 代码一并删除。

2. **`arXiv:2608.17528v1`（*Agent Lightning v1.0: Towards Harnessed Agentic RL*，2026-08-18）全文核查**：
   - 全文检索结果：**`MongoDB`、`SQLite`、`PostgreSQL`、`database`、`LightningStore`、`crash`、`eviction` 及正文 `storage` 出现次数均为 `0`**；论文不包含存储层吞吐/持久化消融，也未给出弃用 `v0.3.0` MongoDB 后端的工程实验论述，仅以“极简原则（约 3,500 行代码）”作为 `v1.0` 重构动机。
   - 论文 §2.1（Figure 10）披露一条关键实测数据：在其 coding-agent RL 训练中，受 retokenization、subagent 分支与上下文摘要影响，**仅 36% 的 rollout 保持为单条合并训练样本，平均每条 rollout 拆分为 2.4 条训练样本**。
   - 论文 §3.1 将 API Gateway 表述为“协调 durable rollout state 的轻量控制面与事实源”，但 Appendix A.1 与 `v1.0` 源码核验证明其仅为单进程无持久化内存服务（K8s Reconciler 仅提供 best-effort 最终一致性，Appendix A.2）。
