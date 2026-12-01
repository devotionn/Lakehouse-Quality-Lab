# Execution ledger

| Area | State | Evidence and boundary |
|---|---|---|
| MySQL to Spark to Iceberg on MinIO | Verified | [Independent reader, object check and integration run](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46607858667) |
| ARM64 core | Verified | [Linux ARM64 job](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46609349156/job/142510254846) |
| Paimon | Verified for five Spark tests | Append, concurrency, deduplication, partial update, aggregation, compaction and snapshot interval replay. |
| AI | Experimental | Fixed-provider evaluator and negative controls. External model performance Not Verified. |
| Reliability | Verified (local service restart) | [AMD64 Full Suite](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46703800202/job/142844264811) runs both MySQL and MinIO interruption and reconciles after recovery. |
| Capacity | Experimental | Small local runs only. Production throughput, cold caches and distributed scale Not Verified. |
| Doris | Implemented / partial Verified | [2 of 3 tests](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46710818627/job/142869465461); stable orders and server timeout passed; typed case failed on numeric representation, rerun required. |
| Kyuubi | Implemented | Genuine JDBC gateway profile; [timeout configuration failure](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46710818627/job/142869465944); corrected duration, rerun required. |
| Management API and SDK | Verified | Local unit tests and [real HTTP/CLI job runner](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46710818627/job/142869466004). Local single-supervisor scope. |
| Distributed faults | Implemented / validation pending | [First standalone run](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46710818627/job/142869466048) reached executor and worker recovery results, but event log read permissions and shuffle scenario failed. |
| Atomic business publication | Implemented | Snapshot pointer and checkpoint share one MySQL transaction; previous manifest time travel assertions added. CI pending. |
| Transactional CDC | Implemented / Experimental | Live MySQL trigger feed on isolated live_orders, separate slot. Binlog capture remains Planned. CI pending. |
| Capacity matrix | Implemented | Actual 10K/100K/1M JDBC ingestion jobs configured. Results pending. |
| Metadata governance | Planned | Gravitino, tenant authorization and experimental metering. |
