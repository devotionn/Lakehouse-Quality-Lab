# ADR 0001 · JDBC catalog and two independent execution backends

Accepted for the MVP. MinIO provides a real S3 API. Iceberg's MySQL-backed JDBC catalog publishes metadata pointers. Spark 4.0 and Iceberg 1.10 use matching Scala 2.13 binaries. The alternative HadoopCatalog relies on filesystem operations and is restricted to local files in this lab. A REST catalog or separate metastore adds a service and belongs in a distinct interoperability test.

Run fast tests without a JVM. Run storage contracts against actual Spark/Iceberg, then repeat the business/accounting gates against both container dependencies. Install Paimon only after a passing Iceberg persistence run. Separate gateway engines and format extensions prevent dependency collisions. Lock Python resolution with uv and verify JAR bytes before startup.

Consequence: MySQL interruption simultaneously affects the source, checkpoints and catalog. Docker process failures cannot establish independent metastore or Spark executor failover in this topology. License choice remains with the repository owner.
