# Execution ledger

**Phase 2 verified executable revision:** 6fc544d4259a53c69ac818c88e187471b51f13e2.
All three workflow matrices succeeded on this revision:
[core](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768371),
[Phase 2](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768752),
[capacity](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768738).
62 unique pytest cases passed across the selected suites; see the
[final acceptance JSON](../evidence/phase2-final-acceptance.json).
The AI evaluator was executed against actual local inference, which failed
the semantic quality gate. This remains an explicit limitation.

| Area | State | Evidence and boundary |
|---|---|---|
| MySQL to Spark to Iceberg on MinIO | Verified | [Independent reader, object check and integration run](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46607858667) |
| ARM64 core | Verified | [Linux ARM64 job](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46609349156/job/142510254846) |
| Paimon | Verified for five Spark tests | Append, concurrency, deduplication, partial update, aggregation, compaction and snapshot interval replay. |
| AI provider | Verified execution / Experimental quality | Fixed-provider evaluator and actual Qwen 0.5B local CPU model. [V1 and V2 evidence](ai-evaluation.md). Model quality gate remains unmet. |
| Reliability | Verified (local service restart) | [AMD64 Full Suite](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46703800202/job/142844264811) runs both MySQL and MinIO interruption and reconciles after recovery. |
| Doris | Verified / Experimental upstream catalog | [3 tests passed](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688408). All 1,000 fields, 3 concurrent sessions, NULL/decimal/date/epoch, refresh/evolution, actual timeout. |
| Kyuubi | Verified | [JDBC contract passed](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688065), 11 checks plus engine process termination. Two CONNECTION engines use the real Iceberg catalog. |
| Management API and SDK | Verified | Unit contracts and [real TCP HTTP/CLI runner](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716873648/job/142891397058), actual initial ingestion from fresh volumes, replay to 4 and 6, seven DQ rules, timeout and rerun. Local single-supervisor scope. |
| Distributed faults | Verified executor, worker, lost shuffle map and actual fetch failure | [4 passed](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716172899/job/142888724684). Real task attempts incremented, actual FetchFailed events, retried stages and 20,000 rows reconciled. [Event-log evidence](../evidence/distributed-shuffle-fetch.json). |
| Atomic business publication | Verified | [Core matrix passed](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652267) with prior snapshot reads during partial publication and new pointer after retry. Manifest-aware expiration remains Planned. |
| Transactional CDC | Verified / Experimental adapter | [Real MySQL triggers](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688432); rollback, I/U/D/I, repeated delivery and failure recovery. Binlog/GTID remains Planned. |
| Capacity matrix | Verified synthetic source | [All three scales](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652421) 10K/100K/1M passed actual JDBC ingestion, replay and reconciliation. OS caches uncontrolled. |
| Metadata governance | Verified metadata authorization | [Gravitino Basic auth and role checks](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879687554), metadata discovery, schema sync, cross-metalake denial. Physical tenant storage isolation remains Planned. |
| Metering | Experimental | Observed request latency and explicit hypothetical rates; bytes unknown are null. |
| Distributed network / disk faults, binlog CDC | Planned | Remaining extension work. |

[Durable evidence index](evidence-index.md) links exact execution records and retained observations with commit, run, job and artifact identifiers.
