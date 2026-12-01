# Compatibility matrix

| Component | Configured version | Runtime evidence |
|---|---|---|
| Spark / Scala / Iceberg | 4.0.1 / 2.13 / 1.10.1 | Spark local[2], file and MySQL JDBC catalogs, actual data and metadata IO |
| MySQL / Connector/J | 8.4.6 / 9.4.0 | MySQL source and Iceberg catalog on AMD64 and ARM64 Linux CI |
| MinIO | RELEASE.2025-09-07T16-13-09Z | Source-built container, S3FileIO reads and writes |
| Paimon | 1.4.2 Spark 4.0 Scala 2.13 runtime | Separate filesystem catalog; Spark merge-engine contracts on AMD64 |
| Python / Java | Python 3.12, Java 21 | Used in CI. Python 3.11 allowed by lockfile; execution Not Verified |
| Optional query services | Unpinned | Planned |

Upstream references: [Spark](https://spark.apache.org/docs/4.0.1/), [Iceberg releases](https://iceberg.apache.org/releases/), [JDBC catalog](https://iceberg.apache.org/docs/1.10.1/jdbc/), [Paimon runtime matrix](https://paimon.apache.org/docs/1.4/spark/quick-start/), [MinIO source release](https://github.com/minio/minio/releases/tag/RELEASE.2025-09-07T16-13-09Z).
