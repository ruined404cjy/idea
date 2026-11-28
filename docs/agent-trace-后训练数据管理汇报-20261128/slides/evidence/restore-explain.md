# 恢复诊断原始执行计划

原件：task-1384.log（内部工作区原件）；主会话 step1389 / JSONL L1386 返回完整输出，step1383记录命令，step1384绑定任务。以下只摘录UPDATE段；事务最终回滚。

独立诊断 UPDATE 为28,946.461ms，聚合子查询loops=6000。P2约22.74秒整体恢复来自另一轮测量，二者分别报告。统计信息成因需要对照验证；物化或预计算的修正效果尚未实测。

```text
--- 3. UPDATE question_state next_member_seq ---
Update on question_state qs  (cost=0.83..16.90 rows=0 width=0) (actual time=28907.475..28907.476 rows=0 loops=1)
  Buffers: shared hit=5666130 dirtied=60 written=45
  ->  Nested Loop  (cost=0.83..16.90 rows=1 width=43) (actual time=0.028..28652.220 rows=6000 loops=1)
        Join Filter: (sub.question_id = qs.question_id)
        Rows Removed by Join Filter: 17997000
        Buffers: shared hit=5593827
        ->  Index Scan using question_state_pkey on question_state qs  (cost=0.41..8.42 rows=1 width=11) (actual time=0.010..6.920 rows=6000 loops=1)
              Index Cond: (run_id = 'diag_rollback_only_run'::text)
              Buffers: shared hit=568
        ->  Subquery Scan on sub  (cost=0.42..8.46 rows=1 width=42) (actual time=0.011..4.594 rows=3000 loops=6000)
              Buffers: shared hit=5593259
              ->  GroupAggregate  (cost=0.42..8.45 rows=1 width=9) (actual time=0.011..4.173 rows=3000 loops=6000)
                    Group Key: memberships.question_id
                    Buffers: shared hit=5593259
                    ->  Index Only Scan using idx_memberships_run_q_rev on memberships  (cost=0.42..8.44 rows=1 width=9) (actual time=0.009..2.574 rows=12003 loops=6000)
                          Index Cond: (run_id = 'diag_rollback_only_run'::text)
                          Heap Fetches: 72017999
                          Buffers: shared hit=5593259
Planning:
  Buffers: shared hit=7 read=2
Planning Time: 0.177 ms
Trigger for constraint question_state_run_id_fkey: time=38.018 calls=6000
Execution Time: 28946.461 ms
ROLLED BACK CLEANLY.
```
