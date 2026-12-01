# Changelog

## Unreleased

* Introduced deterministic mobility ingestion, SQL quality controls, recovery checks and evidence-producing Iceberg and Paimon contracts.
* Added CI gates, local and container execution modes, raw benchmark measurements, and an offline AI evaluation baseline.
* Reproduced a Spark 4.0.1 failure when writing MySQL VARCHAR metadata into Iceberg. The JDBC projection preserves string values and removes source-only length metadata before CTAS.
* Corrected a stale catalog read assertion after independent session writes by refreshing the reader before checking both commits.
* Added the phase-2 audit, actual JDBC Doris and Kyuubi profiles, durable FastAPI job administration and Python SDK.
* Added a two-worker Spark Standalone workload, event logs and isolated executor/worker/shuffle recovery checks.
* Added checkpoint-atomic snapshot manifests, actual transactional trigger CDC and 10K/100K/1M source calibration.
* Added Gravitino governance profile, experimental usage accounting and configurable real-model evaluation using actual synthetic rule reports.
* Verified all core, Phase 2 and scale workloads at 6fc544d4259a53c69ac818c88e187471b51f13e2; retained exact artifacts and CI provenance. Added checksum-verified shared JAR and Allure CLI preparation to address transient Maven failures.
