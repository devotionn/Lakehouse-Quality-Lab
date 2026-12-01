# Phase 2 engineering audit

## Original incident and regression

The AMD64 full workload initially failed on MySQL restart with Connector/J
`Communications link failure` and `EOFException` inside Iceberg JdbcCatalog.
The driver retained pooled connections from before the restart. The fix stops
the old SparkContext, creates a new session/catalog, and reconciles business
keys, money, checkpoint and snapshot after the real service interruption.

| Run | Commit | Outcome |
|---|---|---|
| [Original failure](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46609349156/job/142510254311) | 6725841bebfc388e093b3a03bc780e7e9c0a7cb2 | MySQL restart, stale JDBC connection |
| [Full-suite regression](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46703800202/job/142844264811) | d9bda2fad10e86a68d089c563ba07151279751d0 | Verified: smoke 1, core 12, Paimon 5, both outages, report generated |
| [main full-suite regression](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46704866245/job/142848096915) | d4edf30b64c8e2c53837094370dfc85dfd669239 | Verified |
| [Phase 2 initial setup](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46710190944) | d94140c93f9a0bfd5db947f198f63cc223bf1164 | Failed before ingestion: Make evaluated .env before bootstrap |
| [Second run](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46710818627) | d4bc6162c309e0caa8f8911cb9c01d32c0422c03 | API verified; Doris 2/3, epoch representation difference; Kyuubi invalid timeout format; standalone output permissions and shuffle failure |
| [Third run](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46712237465) | 43febedeb5a3692e1f846f253afe42b2b98b90ea | Doris, HTTP API and trigger CDC passed; concurrent Kyuubi used the same embedded Derby directory; Spark workers shared a host address, confusing local shuffle reads |
| [Phase 2 verified matrix](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527) | e3a4843f03cb854b2155c41080aed43b4234d303 | All six workloads passed. Kyuubi uses an in-memory session catalog with external Iceberg; distributed services use unique bridge addresses |
| [Capacity](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652421) | e3a4843f03cb854b2155c41080aed43b4234d303 | All three populations passed; earlier 10K retry addressed transient Maven HTTP 429 |
| [Strict standalone reliability](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716172899/job/142888724684) | 1e0cf759f571fc2ca5f271ab7965af65de4dbf74 | 4 passed. A synthetic shuffle index loss produced actual FetchFailed events, retried stage attempts and exact persisted Iceberg totals. The same overall run had a separate Doris bootstrap HTTP 429; shared pinned-JAR preparation introduced afterward. |
| [Final Phase 2](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768752) | 6fc544d4259a53c69ac818c88e187471b51f13e2 | All six service jobs passed with Allure generation. The core and capacity workflows at the same revision are green. Shared verified Allure archive eliminated parallel report-download 404 failures. |

Reproduce the original core scope using `make bootstrap`, `make up`,
`make suite MODE=full` and `make report`. The AMD64 persistence job calls
the identical suite. [Core Allure/JUnit/JSON evidence](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46703800202#artifacts).

## Execution and evidence

After `make bootstrap`, run `make up seed ingest` in a new Make invocation.
Each optional workload runs against an independently seeded CI runner.

| Target | Implementation | Evidence |
|---|---|---|
| make doris | Compose doris profile, tests/test_doris.py | artifacts/doris/junit.xml and JSON |
| make kyuubi | infra/kyuubi.Dockerfile, infra/GatewayContract.java, tests/test_kyuubi.py | artifacts/kyuubi/junit.xml and JDBC assertions |
| make api-test | API + SDK, tests/test_api_live.py | artifacts/api-live.xml, api-live.json |
| make distributed | Master and two worker containers, tests/test_distributed.py | artifacts/distributed, per-scenario Spark event logs |
| make live-cdc | src/lakehouse_lab/live_cdc.py and tests/test_live_cdc.py | artifacts/live-cdc.xml, live-cdc.json |
| make manifest | src/lakehouse_lab/publication.py | current-publication.json |
| make capacity LAB_SIZE=10000 | Actual JDBC source, Iceberg publication and timed queries; fresh volumes | artifacts/capacity/10000 |
| make governance | Gravitino Basic authentication, catalog discovery and RBAC | artifacts/governance |
| make ai-local | Checksum-pinned real local model and regression comparison | artifacts/ai-real-v1.json and ai-real-v2.json |

[Read the durable evidence index](evidence-index.md).

Optional services have separate profiles. Stop all active profiles using
`docker compose --profile doris --profile kyuubi --profile distributed --profile governance down`.
The standalone topology uses separate Docker bridge-network hosts so block managers do not confuse worker-local storage; only the master UI is bound to loopback.

The shuffle recovery workload has two contracts. Worker loss invalidates a map
output and can proactively recompute it. The strict missing-index exercise
temporarily moves the single generated shuffle index from the active test
application, requires an actual SparkListenerTaskEnd FetchFailed event and
stage retry, then writes and verifies 20,000 Iceberg records. Neither touches
warehouse files outside the generated test namespace. The prior evidence shows
stage 3 attempt 0 failed for both reducers, stage 2 attempt 1 replayed one
map task and stage 3 attempt 1 succeeded. See the retained [event-log excerpt](../evidence/distributed-shuffle-fetch.json).

## Cross-engine read path

```mermaid
flowchart TD
  W["Spark writer"] --> C["MySQL JDBC Catalog"]
  W --> S["MinIO Iceberg objects"]
  G["Kyuubi JDBC gateway"] --> E["Kyuubi Spark SQL engine"]
  D["Doris SQL engine"] --> C
  E --> C
  D --> S
  E --> S
  D --> R["Typed reconciliation"]
  E --> R
```

Doris 4.1.5 JDBC Catalog support is experimental upstream. Its catalog_name is
the writer's lab catalog identifier. Tests hold publication stable during
cross-engine reads. Kyuubi launches actual Spark applications for JDBC
CONNECTION sessions. Its local authentication configuration establishes
only the experimental gateway lifecycle and session isolation.

## Snapshot consistency protocol

```mermaid
sequenceDiagram
  participant P as Publisher
  participant I as Iceberg
  participant M as MySQL manifest
  participant R as Consumer
  R->>M: Read checkpoint and manifest
  P->>I: Commit state and derived tables
  Note over P,I: Intermediate table commits
  R->>I: Read previous pinned snapshots
  P->>M: Insert manifest and advance checkpoint
  M-->>P: Atomic transaction commit
  R->>M: Read new manifest
  R->>I: Read new pinned snapshots
```

The atomic unit is the MySQL pointer transaction. Consumers use the returned
snapshot ID per table with VERSION AS OF; direct head reads may still observe
partial publication. Historical snapshots require retention. Existing
pre-manifest deployments obtain a manifest at the next successful publication
with a higher watermark. A missing manifest at an old checkpoint is an explicit lookup error.

## Recovery sequence

```mermaid
sequenceDiagram
  participant T as Reliability test
  participant S as Spark session
  participant D as MySQL service
  T->>S: Reconcile before restart
  T->>D: Stop owned service
  T->>D: Confirm connection failure
  T->>D: Start and wait for health
  T->>S: Stop old session
  T->>S: Create new session and catalog
  S->>D: New JDBC connection
  T->>S: Reconcile after restart
```
