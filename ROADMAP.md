# Roadmap

1. Maintain the core acceptance chain and its deterministic failure controls. Require observable loss, duplicates and stale reads to fail regression tests.
2. Extend snapshot-pinned, multi-table publication for consumers that require atomic reporting across tables. Validate live CDC ordering with Debezium or Flink CDC independently of the mock outbox.
3. Compare Paimon change-stream deletes with its audit log and a real streaming consumer. Add durable consumer state and process-level restart tests.
4. Gate external catalogs, SQL gateway identities and metadata governance on real service contracts. Record edition, architecture and deployment limits independently.
5. Add a distributed Spark topology before testing independent executor failure. Extend latency, disk quota and recovery-point experiments with isolated disposable volumes.
6. Calibrate capacity on declared hardware with larger populations, controlled caches, raw Spark event logs and container telemetry. Compare real providers only against versioned, grounded AI evaluation cases.

See docs/implementation-status.md for the distinction between executed checks, configured components and planned work.
