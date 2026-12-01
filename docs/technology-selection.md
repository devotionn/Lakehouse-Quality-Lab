# Technology selection

| Component | Job | Decision and trade-off |
|---|---|---|
| Iceberg v2 | Core storage | Stable field IDs, snapshots, optimistic commits and separate physical metadata allow independent correctness oracles and actual file inspection. |
| Paimon | Second format | Primary-key merge engines expose order-sensitive semantics that an Iceberg MERGE alone cannot establish. Kept in a separate JVM/classpath. |
| Spark SQL | Compute and assertions | One process can use JDBC, distributed SQL comparisons and native table-format extensions. Minimal execution uses two local threads. Cluster failover needs separate tests. |
| MySQL JDBC catalog | Metadata commit authority | Reuse the source server in the local lab. Reduces container count. Production separation and independent source/catalog outage tests require another catalog service. |
| MinIO S3 API | Object IO | Exercise the actual object protocol and distinguish data object creation from atomic catalog commit. Disk-backed tests complement this path. |
| Pytest / Allure | Orchestration / evidence | Independent fixtures isolate tests; markers select costly workloads; output ties assertions to raw SQL, snapshots and per-rule evidence. |
| Doris / Kyuubi / Gravitino | Optional query engine / SQL gateway / metadata governance | Doris reads external tables. Kyuubi owns SQL sessions and engine sharing. Gravitino models metalakes/catalogs/namespaces. Each requires its own compatibility gate. |
| SQL DQ and fixed AI provider | Reconciliation and offline evaluation | Compute differences near data. Keep sampled evidence bounded. Version deterministic AI oracles separately from observed model responses. |
