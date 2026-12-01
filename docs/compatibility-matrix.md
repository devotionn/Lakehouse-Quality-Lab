# Compatibility matrix

| Component | Configured version | Runtime evidence |
|---|---|---|
| Spark / Scala / Iceberg | 4.0.1 / 2.13 / 1.10.1 | Spark local[2], file and MySQL JDBC catalogs, actual data and metadata IO |
| MySQL / Connector/J | 8.4.6 / 9.4.0 | MySQL source and Iceberg catalog on AMD64 and ARM64 Linux CI |
| MinIO | RELEASE.2025-09-07T16-13-09Z | Source-built container, S3FileIO reads and writes |
| Paimon | 1.4.2 Spark 4.0 Scala 2.13 runtime | Separate filesystem catalog; Spark merge-engine contracts on AMD64 |
| Python / Java | Python 3.12, Java 21 | Used in CI. Python 3.11 allowed by lockfile; execution Not Verified |
| Doris | 4.1.5 all-in-one, immutable image digest | External JDBC catalog and MinIO; initial typed reconciliation failed on epoch representation. [Official documentation](https://doris.apache.org/docs/4.x/lakehouse/metastores/iceberg-jdbc/) |
| Kyuubi | 1.12.0, Spark 4.0.1 Java 17 image | Java JDBC shaded 1.12.0; AMD64 gateway binaries. [Release](https://kyuubi.apache.org/release/1.12.0.html) |
| Spark Standalone | 4.0.1 Scala 2.13, Java 17 pinned image | Docker bridge-network profile, two independently advertised workers; [standalone guide](https://spark.apache.org/docs/4.0.1/spark-standalone.html) |
| FastAPI / HTTPX / Uvicorn | 0.165.0 / 0.29.0 / 0.55.0 | Python 3.12 with locked dependencies, TestClient and real Uvicorn |
| Gravitino | 1.3.1, pinned image | Verified on AMD64: Basic authenticated users, JDBC MySQL catalog, REST metadata RBAC. [Official catalog](https://gravitino.apache.org/docs/1.3.1/jdbc-mysql-catalog/) |
| Local real model | llama.cpp b12900 / Qwen2.5-0.5B Q4_K_M | Both SHA-256 pinned. CPU inference verified; model semantic quality insufficient. |

Upstream references: [Spark](https://spark.apache.org/docs/4.0.1/), [Iceberg releases](https://iceberg.apache.org/releases/), [JDBC catalog](https://iceberg.apache.org/docs/1.10.1/jdbc/), [Paimon runtime matrix](https://paimon.apache.org/docs/1.4/spark/quick-start/), [MinIO source release](https://github.com/minio/minio/releases/tag/RELEASE.2025-09-07T16-13-09Z).
