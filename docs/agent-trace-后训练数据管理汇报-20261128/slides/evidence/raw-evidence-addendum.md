# ARM 与回归测试原始证据定位

核对日期：2026-11-28。仅阅读历史输出，未重跑。

## ARM 16k / 40k stdout

- 原始 stdout：`内部原始记录/task-1249.log`，物理行6为16,000条，行7为40,000条（按LF计行；scp进度条含单独CR，Python通用换行会误计为8/9）。
- 当时快照：`内部原始记录/transcript_full.jsonl` L1250（step1253，16k）、L1271（step1274，16k和40k）。

```text
[TIER DONE] N=4000 R=4: {"questions": 4000, "rollouts": 4, "trajectories": 16000, "corpus_sha256": "d8b0d182628a9a59b078a4dbd54824810e490a409b484583ccf4269feb57f1de", "raw_payload_gib": 4.476, "populate_s": 109.51, "steady_rss_gib": 6.507, "steady_hwm_gib": 6.507, "rss_to_raw_ratio": 1.454, "save_s": 40.48, "save_after_hwm_gib": 6.519, "pickle_file_gib": 6.164, "pickle_file_mib": 6312.4, "load_s": 6.25, "load_rss_gib": 6.244, "load_hwm_gib": 6.248, "restored_trajectories": 16000}
[TIER DONE] N=10000 R=4: {"questions": 10000, "rollouts": 4, "trajectories": 40000, "corpus_sha256": "d8b0d182628a9a59b078a4dbd54824810e490a409b484583ccf4269feb57f1de", "raw_payload_gib": 11.191, "populate_s": 274.28, "steady_rss_gib": 15.928, "steady_hwm_gib": 15.928, "rss_to_raw_ratio": 1.423, "save_s": 115.8, "save_after_hwm_gib": 15.975, "pickle_file_gib": 15.413, "pickle_file_mib": 15782.7, "load_s": 16.4, "load_rss_gib": 15.583, "load_hwm_gib": 15.591, "restored_trajectories": 40000}
```

## stdout 与脚本绑定

- JSONL L1242（step1245）`edit_file.Replacement` 保存移除numpy依赖后的纯标准库 `_CalRun` / `_save_worker` 修改原文。审计展开副本：`payload-1245-0-Replacement.txt`。
- JSONL L1245（step1248）`run_command.CommandLine` 将本地 `scratch/arm_cal_runner.py` scp 到 `鲲鹏 ARM 节点:/tmp/exgrpo_arm_cal/arm_cal_runner.py`，并启动 `bench_scale --tiers 4000,10000,25000 --rollouts 4`；语料为 `/tmp/exgrpo_arm_cal/local/exgrpo-pg-bench/swesmith-512.jsonl`。
- JSONL L1246（step1249）将同一启动命令绑定至后台 `task-1249` 及上述 stdout 日志。
- 当前可读脚本：`内部原始记录/arm_cal_runner.py`：L201 `_CalRun`，L221 `_save_worker`，L307 `pickle.dump`，L338 `_load_worker`，L344 `pickle.load`，L357 `run_scale_suite`，L387合并save/load结果，L390打印 `[TIER DONE]`。
- 当前脚本包含 step1245 Replacement 的完整原文：`true`；当前SHA256：`39fc36bcbe1fb8d5616c1d3859b43a8b4d9961834b7b6fc022c41002347ab4ef`。该SHA用于本次快照，历史执行未记录远端文件SHA；执行绑定依据上述scp及启动日志。
- ARM为同构对象图容量/序列化校准；E4的ThreadPoolExecutor属于另一实验，二者不混用进程口径。

## 211个测试的组成

- 单元：`内部原始记录/transcript_full.jsonl` L999（step1000）原始输出：`169 passed, 8 subtests passed in 9.28s`。
- 集成：`内部原始记录/task-1005.log` L2：`42 passed in 118.98s (0:01:58)`。
- 211 = 169 + 42；8个subtests单列。task1005本身只证明42个集成测试通过。

集成测试启动命令在 AGY JSONL L1003（step1004）；L1004（step1005）绑定任务日志。
