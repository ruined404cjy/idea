# 本次补充的一手来源与口径更新

核查日期：2026-11-28。

## ExGRPO论文第二版

[arXiv:2510.02245v2](https://arxiv.org/html/2510.02245v2)，2026-02-28修订。Table 1给出Qwen2.5-Math-7B六项数学均值45.3→48.3。附录E.5、Table 8增加：

| 指标 | On-Policy | ExGRPO |
|---|---:|---:|
| 7B平均单步时间 | 155.38秒 | 184.92秒 |
| 作者训练结束时经验池 | — | 202,011条，约1.77 GB |

单步时间增加约19%。该数据是作者的数学任务训练结果，与本地长轨迹存储基准分别解释。总训练时间仍需结合步数和目标效果比较。

## 其它一手核验

- [Agent Lightning v1固定store.py](https://github.com/microsoft/agent-lightning/blob/2070bad5113e52f1aa2e5bdba822d4b24b197c05/agentlightning/server/store.py)：在线运行状态采用模块级dict/list。
- [v0.3.0固定sqlite.py](https://github.com/microsoft/agent-lightning/blob/3b5d733861cf313fc09821a23240bbdf3cb2ee5b/agentlightning/store/sqlite.py)：TODO占位。
- [vLLM / Agent Lightning官方博客](https://vllm.ai/blog/2025-10-22-agent-lightning)：推理采样token与文本重新分词可能不一致，支持保存原始token ID。
- [TransferQueue固定README](https://github.com/Ascend/TransferQueue/blob/8c87197de9944cfe1eeb7fd373c7373dbb35485d/README.md)：后训练流中的字段级数据管理与存储传输。
- [DAPO v2](https://arxiv.org/html/2503.14476v2)：§3.5与§4.1中的17K题库、512×16候选、20,480生成上限用于公开规模备问。

## 经验字段与采集顺序

固定提交为 `01f4ae066249e6965ce0d5512ccdf99a12895c74`。核查下载文件的URL与SHA256见[摘要清单](fixed-source-sha256.json)，完整作者代码通过固定链接访问。

| 结论 | 固定源码位置 |
|---|---|
| CPU经验条目保存text与逐token old_log_prob；生成ID用于解码文本 | [experience_trainer_ops.py:43–57](https://github.com/ElliottYan/LUFFY/blob/01f4ae066249e6965ce0d5512ccdf99a12895c74/ExGRPO/exgrpo/verl/verl/mix_src/experience/experience_trainer_ops.py#L43-L57) |
| 评分后用更新前模型计算概率并采集经验，随后更新actor | [trainer:411–421](https://github.com/ElliottYan/LUFFY/blob/01f4ae066249e6965ce0d5512ccdf99a12895c74/ExGRPO/exgrpo/verl/verl/mix_src/mix_trainer_experience.py#L411-L421)；[更新:508–509](https://github.com/ElliottYan/LUFFY/blob/01f4ae066249e6965ce0d5512ccdf99a12895c74/ExGRPO/exgrpo/verl/verl/mix_src/mix_trainer_experience.py#L508-L509) |
| 批内候选成功率严格超过0.35后切换混合 | [trainer:402、538](https://github.com/ElliottYan/LUFFY/blob/01f4ae066249e6965ce0d5512ccdf99a12895c74/ExGRPO/exgrpo/verl/verl/mix_src/mix_trainer_experience.py#L538)；[脚本:27–37](https://github.com/ElliottYan/LUFFY/blob/01f4ae066249e6965ce0d5512ccdf99a12895c74/ExGRPO/exp_scripts/run_exgrpo.sh#L27-L37) |
| 经验题数取可用数量与目标Bρ的较小值，普通题补足 | [collate:131–165](https://github.com/ElliottYan/LUFFY/blob/01f4ae066249e6965ce0d5512ccdf99a12895c74/ExGRPO/exgrpo/verl/verl/mix_src/experience/experience_collate_fn.py#L131-L165) |
| 每50步保存；关闭优势标准差缩放 | [脚本:77–92](https://github.com/ElliottYan/LUFFY/blob/01f4ae066249e6965ce0d5512ccdf99a12895c74/ExGRPO/exp_scripts/run_exgrpo.sh#L77-L92) |

熵评分分支的掩码表达式选择padding位置，与按有效响应token评分的描述存在差异，需算法验证。定位：[experience_helpers.py:126–146](https://github.com/ElliottYan/LUFFY/blob/01f4ae066249e6965ce0d5512ccdf99a12895c74/ExGRPO/exgrpo/verl/verl/mix_src/experience/experience_helpers.py#L126-L146)。

概率校正的对象是同一前缀下已生成token的概率比。标准GRPO使用裁剪，论文ExGRPO混合更新采用权重变换；就优势计算而言，本报告算例使用关闭标准差缩放后的奖励减均值。[论文v2 §2、附录E.1](https://arxiv.org/html/2510.02245v2)

## 核心字节与解码对象字节

| 对象 | 固定计量 | B=128、ρ=0.50、R=4时 |
|---|---|---|
| 核心字节 | 文本、token ID、旧log_probs三段之和 | 短数学256×16 KiB=4 MiB；长轨迹256×294 KiB≈73.5 MiB |
| 解码对象字节 | 核心字节加pool_text、标识/版本及可选consumer_view等可变长字段 | 长轨迹全候选约100.5 MiB；固定首条64条约25.4 MiB |

计数是对象字段大小，网络传输字节另测。原工作区：[memory.py:45–80](../../../../.claude/worktrees/exgrpo-pg-20261124/labs/exgrpo-pg/src/exgrpo_pg/memory.py:45)、[bench_store.py:257](../../../../.claude/worktrees/exgrpo-pg-20261124/labs/exgrpo-pg/scripts/bench_store.py:257)。

## 基础实验与读取计量

E1比较短数学与长编码文本；E2固定客户端缓存64 MiB、增加活跃题数；E3改变B、ρ、R及缓存C；E4测保存、恢复和线程提交。容量对照固定R=4，读取对照还测1、12。

基础结果159次PASS；补充结果104次，其中102次PASS、2次达到预设内存阈值而主动停止。请求参数的`.req.json`不计独立运行。合计263次、261次PASS；211项回归来自既有169项单元和42项PG集成测试输出。ARM原件与测试定位见[原始输出摘录](raw-evidence-addendum.md)。

P1每轮12步、独立3轮，汇总各轮读取中位数的中位数。读计时截止客户端解码与校验，存储循环选取候选进行协议检查。各分项单独汇总，不将分项和视为总耗时的完整分解。原工作区：[P1–P4汇总](../../../../.claude/worktrees/exgrpo-pg-20261124/research/exgrpo-pg-migration-20261124/results/path_a/path_a_summary.json)。包内[摘要及原件哈希](benchmark-extracts.json)保留原始数值。

| B=128、R=4读取方式 | 中位毫秒 | SQL/步 | 解码对象MiB/步 |
|---|---:|---:|---:|
| memory | 25.4 | — | 100.5 |
| pg_baseline | 3891.9 | 193.0 | 100.5 |
| pg_indexed_1ofR | 442.6 | 3.0 | 25.4 |
| pg_pooled | 2201.6 | 193.0 | 100.5 |
| pg_pooled_batch | 1861.1 | 6.0 | 100.5 |

优化后PG仍为内存约73倍。固定首条同时改变选择规则和查询路径；R=12的17.59倍相对于初始按题短连接PG路径，包含两种变化。

P3始终512 MiB容器限额、shared_buffers=128MB；关系数据151 MiB→4.30 GiB，TOAST缓冲命中83.4%→27.2%，读取1,809.4→2,111.8毫秒。条件为本机NVMe、串行读、保留OS缓存。P2的24,000条关系总大小4.28 GiB，TOAST占97.8%；PG检查点1.29 MiB为清单文件加WAL位置差，日常摄入和后台刷页另计。

## 线程与请求计数

单客户端进程使用ThreadPoolExecutor；有效吞吐为128个唯一组除以接收全部请求阶段耗时，训练步发布和回读在其后。实现：[bench_recovery.py:154–240](../../../../.claude/worktrees/exgrpo-pg-20261124/labs/exgrpo-pg/scripts/bench_recovery.py:154)。逐轮原始JSON字段与SHA256见[包内摘录](benchmark-extracts.json)。

| 原始文件 | 首次成功 | 重复 | 冲突 | 意外失败 | 请求数 | 发布及回读 |
|---|---:|---:|---:|---:|---:|---|
| e4_conc_p1__postgres__rep1.json | 128 | 13 | 3 | 0 | 144 | True |
| e4_conc_p1__postgres__rep2.json | 128 | 13 | 3 | 0 | 144 | True |
| e4_conc_p1__postgres__rep3.json | 128 | 13 | 3 | 0 | 144 | True |
| e4_conc_p4__postgres__rep1.json | 128 | 13 | 3 | 0 | 144 | True |
| e4_conc_p4__postgres__rep2.json | 128 | 13 | 3 | 0 | 144 | True |
| e4_conc_p4__postgres__rep3.json | 128 | 13 | 3 | 0 | 144 | True |

每个并发度3轮、432次请求；1与4线程两档合计864次。各档中位有效吞吐4.50与11.60组/秒。检查覆盖请求分类、发布修订号及回读条数。

## 独立恢复诊断

24,000条运行状态恢复22.74秒。另一次回滚诊断中UPDATE耗时28.95秒，相关节点估计1行、实际6,000行，聚合循环6,000次。刷新统计信息与物化方案待对照试验。[诊断计划摘录](restore-explain.md)
