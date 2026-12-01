# Execution ledger

| Area | State | Evidence and boundary |
|---|---|---|
| MySQL to Spark to Iceberg on MinIO | Verified | [Independent reader, object check and integration run](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46607858667) |
| ARM64 core | Verified | [Linux ARM64 job](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46609349156/job/142510254846) |
| Paimon | Verified for five Spark tests | Append, concurrency, deduplication, partial update, aggregation, compaction and snapshot interval replay. |
| AI | Experimental | Fixed-provider evaluator and negative controls. External model performance Not Verified. |
| Reliability | Experimental | MySQL restart invalidated the JDBC pool. Recovery opens a new Spark session before reconciliation. |
| Capacity | Experimental | Small local runs only. Production throughput, cold caches and distributed scale Not Verified. |
| Governance | Planned | Doris, Kyuubi, Gravitino, tenant authorization and metering. |
| Distributed faults | Planned | Independent executor loss, network impairment and disk exhaustion. |
