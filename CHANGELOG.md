# Changelog

## Unreleased

* Introduced deterministic mobility ingestion, SQL quality controls, recovery checks and evidence-producing Iceberg and Paimon contracts.
* Added CI gates, local and container execution modes, raw benchmark measurements, and an offline AI evaluation baseline.
* Reproduced a Spark 4.0.1 failure when writing MySQL VARCHAR metadata into Iceberg. The JDBC projection preserves string values and removes source-only length metadata before CTAS.
* Corrected a stale catalog read assertion after independent session writes by refreshing the reader before checking both commits.
