# Roadmap

1. Maintain the core acceptance chain and its deterministic failure controls. Require observable loss, duplicates and stale reads to fail regression tests.
2. Maintain the implemented snapshot manifest and transactional trigger CDC; add manifest-aware retention and independent binlog/GTID ingestion with Debezium or Flink CDC.
3. Compare Paimon change-stream deletes with its audit log and a real streaming consumer. Add durable consumer state and process-level restart tests.
4. Extend verified external-engine contracts to production authorization, catalog refresh latency, additional formats and isolated tenant data/storage identities.
5. Extend the two-worker Spark topology with network latency, disk quota, cross-host deployment and recovery-point experiments.
6. Calibrate capacity on declared hardware with larger populations, controlled caches, raw Spark event logs and container telemetry. Compare real providers only against versioned, grounded AI evaluation cases.

See docs/implementation-status.md for the distinction between executed checks, configured components and planned work.
