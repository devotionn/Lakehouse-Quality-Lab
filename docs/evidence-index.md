# Actual execution evidence

Evidence files are copied observations from successful Actions artifacts or
local model runs. Each has its source execution identifiers.

## Final acceptance of Phase 2

Verified executable revision: [6fc544d4259a53c69ac818c88e187471b51f13e2](https://github.com/devotionn/Lakehouse-Quality-Lab/commit/6fc544d4259a53c69ac818c88e187471b51f13e2).

| Workflow | Result | Evidence |
|---|---|---|
| [Core regression](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768371) | Fast 34, AMD64 core 12, Paimon 5, both outages, ARM64 core 12 | [Allure/JUnit/JSON](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768371#artifacts) |
| [Phase 2 integration](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768752) | All six service jobs green, 11 pytest cases | [Allure/JUnit/JSON + Spark Event Logs](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768752#artifacts) |
| [Capacity calibration](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768738) | 10K, 100K, 1M each passed actual ingestion and replay | [Raw timings + Event Logs](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768738#artifacts) |

[Machine-readable final acceptance](../evidence/phase2-final-acceptance.json) includes
each artifact's verified ZIP SHA-256, job ID, exact XML counts, actual recovery
measurements, API manifests, strict FetchFailed and stage retry evidence.
[Retained JUnit XML files](../evidence/junit) prove no failures, errors or skips
in the executed selections. Counting the unique selected cases yields
34 + 12 + 5 + 11 = 62. ARM64 repeats core cases and the smoke test is repeated.

Final capacity observations (seconds, independent 4-vCPU CI hosts):

| Orders | Seed | Actual JDBC full-load | Replay | First query | Exact raw file |
|---:|---:|---:|---:|---:|---|
| 10,000 | 0.410 | 8.230 | 2.810 | 0.107 | [Final 10K](../evidence/capacity-final-10000.json) |
| 100,000 | 4.745 | 11.673 | 3.460 | 0.162 | [Final 100K](../evidence/capacity-final-100000.json) |
| 1,000,000 | 32.122 | 17.584 | 5.169 | 0.169 | [Final 1M](../evidence/capacity-final-1000000.json) |

The P95/P99 samples remain descriptive because each query has only three
observations. Full-load seconds exclude the separately timed MySQL seed;
no production throughput or controlled cold-cache claim is made.

## Earlier regressions and independent runs

| Area | Execution | Retained JSON |
|---|---|---|
| Incident regression | [46703800202](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46703800202), d9bda2fad10e86a68d089c563ba07151279751d0 | [MySQL/MinIO before and after](../evidence/core-recovery.json) |
| Full and ARM64 core | [46713652267](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652267), e3a4843f03cb854b2155c41080aed43b4234d303 | Allure HTML, JUnit and JSON in persistence-results-amd64 and persistence-results-arm64 |
| Doris | [3 passed](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688408) | [Orders](../evidence/doris-orders.json), [types](../evidence/doris-types.json), [timeout](../evidence/doris-timeout.json) |
| Kyuubi | [1 Pytest, 11 JDBC checks](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688065) | [JDBC](../evidence/kyuubi-jdbc.json), [lifecycle](../evidence/kyuubi-lifecycle.json) |
| API | [1 live HTTP test](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688213) | [Real API jobs and timeout](../evidence/api-live.json) |
| API real publication | [1 strengthened live HTTP test](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716873648/job/142891397058), f596faf3ca31142e860fe3bd6bec12d5379647b2 | [Actual initial full load and replay to 4/6](../evidence/api-real-ingest-replay.json) |
| Standalone | [3 recovery tests](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688324) | [Executor](../evidence/distributed-executor.json), [worker](../evidence/distributed-worker.json), [shuffle](../evidence/distributed-shuffle.json) |
| Standalone FetchFailed | [4 recovery tests](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716172899/job/142888724684), 1e0cf759f571fc2ca5f271ab7965af65de4dbf74 | [FetchFailed events, retried stages and exact persisted totals](../evidence/distributed-shuffle-fetch.json) |
| Trigger CDC / publication | [1 passed](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688432) | [Exact source and Iceberg publication](../evidence/live-cdc.json) |
| Gravitino | [1 passed](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879687554) | [Schema, RBAC and usage](../evidence/metadata-governance.json) |

[Phase 2 artifacts](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527#artifacts) include JUnit XML, JSON and Allure. Standalone artifacts additionally contain raw Spark Event Logs.

## Capacity calibration

Each job executed three aggregate and three join queries, actual JDBC source
seed/full load and mock replay. Different 4-vCPU CI host models were used.
Spark driver heap 1 GiB, local[2], MySQL 768 MiB, MinIO 640 MiB. OS and object
caches were not cleared; first query follows ingestion, repeat queries reuse JVM.

| Orders | Seed (s) | Full load (s) | Replay (s) | First query (s) | Raw measurements |
|---:|---:|---:|---:|---:|---|
| 10,000 | 0.620 | 12.104 | 3.491 | 0.193 | [10000](../evidence/capacity-10000.json) |
| 100,000 | 5.271 | 12.449 | 4.161 | 0.192 | [100000](../evidence/capacity-100000-rerun.json) |
| 1,000,000 | 32.183 | 17.578 | 5.106 | 0.178 | [1000000](../evidence/capacity-1000000-rerun.json) |

[Complete capacity matrix + event logs](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652421#artifacts).
Earlier independent runs: [100K](../evidence/capacity-100000.json) and
[1M](../evidence/capacity-1000000.json). Percentiles from three observations are descriptive.

## Local real AI

[Executed DQ gold](../evidence/ai-observed-gold.json) ·
[Qwen JSON-only baseline](../evidence/ai-real-v1.json) ·
[Qwen schema-constrained revision](../evidence/ai-real-v2.json).
Predictions, token counts and latencies are retained. Model semantic quality
remains insufficient. Reproduce with `make ai-local` on Linux AMD64.
