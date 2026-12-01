# Acceptance specification

All business records must be synthetic. A running container cannot satisfy a data assertion. Each row below identifies the invariant that drives implementation and acceptance.

| ID | Observable outcome |
|---|---|
| LAB-01 | A fresh minimal stack accepts a MySQL seed, Spark reads it over JDBC, commits Iceberg data in MinIO, and a separate Spark process reads the expected totals. |
| DATA-01 | A fixed seed and size reproduce every entity byte for byte. The golden reference is independent of Spark SQL. Memory use during generation is bounded. |
| SYNC-01 | Only events with sequence in (checkpoint, high] are applied. A retry after a committed write and before checkpoint persistence has the same logical result. Deletes and older events cannot resurrect obsolete rows. |
| DQ-01 | SQL computes mismatch counts and emits at most five samples. A deliberately broken fixture must trigger the corresponding rule. |
| ICE-01 | A new session sees only committed snapshots. Read the parent, manifests and files, change schema and partition specs, then reconcile historical/current rows. |
| PAIMON-01 | Exercise merge semantics only after the core acceptance gate. |
| GOV-01 | Two engines agree on a synthetic typed result. Sessions, permissions, timeouts and usage accounting require independent assertions. |
| REL-01 | Inject recoverable failures within one isolated lab and retain before/after reconciliation. |
| PERF-01 | Preserve raw timings, environment and limitations for every measured distribution. |
| AI-01 | Score a versioned fixture without a model key and detect a deliberate regression. |
| CI-01 | PR gates run fast tests. Scheduled/manual gates execute the real persistence path and upload evidence even on failure. |
