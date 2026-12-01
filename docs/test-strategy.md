# Scenario traceability

Rows below give the mechanism, failure mode, controlled input, oracle and evidence entry. Pytest markers and Makefile targets select backends. File-backed and Compose runs must be attributed separately.

| ID | Principle and risk | Test design, data and assertion | Evidence |
|---|---|---|---|
| LAB-01 | A healthy service may contain no data | Separate Spark read plus source COUNT/SUM, golden city totals and actual S3 object size | test_e2e.py, business-smoke.json |
| DATA-01 | Seed drift invalidates comparisons | Hand-calculated first three amounts 121,134,147 and repeated byte-identical CSV/JSON Lines exports | test_dataset.py |
| DQ-01 | A rule can silently ignore bad data | Clean fixture plus twelve one-fault populations. Count all differences and sample five. | test_quality.py, quality/{run}/{rule}.json |
| SYNC-01 | Acknowledgement loss can double apply or lose deletes | Deliver duplicate, stale, deleted and reinserted keys, stop after state commit and before checkpoint; repeat the bounded interval. | test_e2e.py, recovery and replay JSON |
| ICE-01 | Commit ancestry and readers diverge | INSERT 1/2, UPDATE 1, DELETE 2; read snapshot ID, roll back and compare exact rows. | test_history_and_rollback, history JSON |
| ICE-02 | Field position or partition spec can corrupt mixed files | Add/rename/reorder/drop, widen INT, reject BOOLEAN, read old/new rows and inspect spec IDs. Count planned files with and without a bucket predicate. | test_schema_partition_evolution, test_planned_files_follow_partition_filter |
| ICE-03 | Small file rewrite or expiration loses data | Three single-row writes, rewrite, compare rows, expire obsolete history, re-read active snapshot. | test_compaction_and_expiration, compaction JSON |
| ICE-04 | MOR may leave deleted rows visible | Store ten rows in one file, delete one; assert remaining keys and actual position-delete file content code. | test_mor_delete_files |
| ICE-05 | Staged/competing transactions expose uncommitted data | Stage overwrite in Java API, commit concurrent SQL update; assert validation failure, current and historical values. Two independent sessions append distinct rows. | test_transactions.py, conflict and concurrent JSON |
| ICE-06 | Files may be durable before catalog publication | Stage a real extra Parquet object, read count and snapshot, discover and expire aged filesystem orphan. S3 case removes only its generated test object. | test_unpublished_data_file, orphan JSON |
| PAIMON-01 | PK semantics depend on merge engine | 50 versions, duplicate and late events, delete/reinsert; partial update preserves b; sum accumulates a. Two concurrent append writers. Re-read snapshot interval. | test_paimon.py, paimon-*.json |
| REL-01 | Endpoint recovery can hide loss | Stop owned dependency, observe failed access, restart, compare MySQL and Iceberg distinct keys, amount, checkpoint and snapshot. | scripts/chaos.py |
| PERF-01 | Warmup and small samples bias tail latency | Parameterize N, workers, rounds; store every timed observation, file counts and process measurements. | benchmark-*.json |
| AI-01 | Good-looking model output can cite absent evidence | Evaluate fixed provider, then deliberately return a malformed response and fabricated citation. | test_ai.py, ai-evaluation.json |
| GOV-02 | Different SQL engines can disagree on types or visibility | Doris compares full order fields, aggregate, NULL, fixed Decimal, DATE, epoch and refreshed schema; Kyuubi JDBC validates real Spark engine and session lifecycle. | test_doris.py, test_kyuubi.py |
| API-01 | Lost HTTP response or duplicate submit can double execute | Durable state, idempotency key conflict, role checks, SDK retry, real server/CLI execution and timeout. | test_api.py, test_api_live.py |
| REL-02 | Executor or worker loss can corrupt tasks or intermediate results | Independently interrupt owned standalone workers/executors; assert attempts, event logs, shuffle result and persisted Iceberg totals. | test_distributed.py |
| SYNC-02 | Consumers can observe incomplete multi-table publication | Fail before checkpoint, keep old manifest, retry and compare pinned old/new versions. | test_e2e.py |
| CDC-01 | Actual source transactions may roll back or duplicate delivery | Trigger source DML, rollback, repeated sync and state reconciliation. | test_live_cdc.py |
| GOV-03 | Metadata discovery may expose another tenant | Gravitino Basic authentication, real source discovery, change schema, grant reader and deny cross-metalake access. | test_governance.py |
| AI-02 | Evaluation may use fabricated input reports | Build gold from actual executed rule failures, score structured root-cause labels and account for tokens/price when supplied. | test_ai_provider.py |

## SQL comparisons

A validator executes trusted SELECT statements that return one row per mismatch. The database counts them; a separate bounded query returns up to five examples. Run comparisons on a stable publication. Schema errors are explicit ERROR results. The SQLite staging pack accepts intentionally malformed inputs; the Spark baseline pack checks physical schema types and reconciles the warehouse.

For hash reconciliation the two inputs share an explicit field/type schema, sorted column names, trimmed case-sensitive strings, UTC microsecond timestamps, Decimal(38,4) and JSON-array null markers. Values beyond the chosen decimal scale are rounded. Unicode code points are preserved; specify an additional transform when equivalence across Unicode normalization forms is required. Buckets group SHA-256 digests and their frequencies, retaining duplicate multiplicity. Digest equality is probabilistic. Use field-level and partition-level comparisons to drill down. Bounded samples illustrate failures and cannot prove full equality.
