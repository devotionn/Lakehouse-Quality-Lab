# 兼容性矩阵

| 组件 | 配置版本 | 执行证据 |
|---|---|---|
| Spark / Scala / Iceberg | 4.0.1 / 2.13 / 1.10.1 | local[2]、文件与 JDBC Catalog、实际数据和元数据 IO |
| MySQL / Connector/J | 8.4.6 / 9.4.0 | AMD64/ARM64 Linux 源库与 Catalog |
| MinIO | RELEASE.2025-09-07T16-13-09Z | 源码构建容器，S3FileIO 读写 |
| Paimon | 1.4.2 Spark 4.0 Scala 2.13 | 独立文件 Catalog，AMD64 Merge 契约 |
| Python / Java | 3.12 / 21 | CI 实测；锁文件允许 Python 3.11，未验证 |
| Doris | 4.1.5 all-in-one 固定镜像摘要 | JDBC 外部 Catalog/MinIO；初期 epoch 表示对账失败。[官方说明](https://doris.apache.org/docs/4.x/lakehouse/metastores/iceberg-jdbc/) |
| Kyuubi | 1.12.0，Spark 4.0.1 Java 17 | Java JDBC shaded 1.12.0，AMD64。[发布](https://kyuubi.apache.org/release/1.12.0.html) |
| Spark Standalone | 4.0.1 Scala 2.13 Java 17 固定镜像 | Docker bridge 双独立 Worker。[指南](https://spark.apache.org/docs/4.0.1/spark-standalone.html) |
| FastAPI / HTTPX / Uvicorn | 0.165.0 / 0.29.0 / 0.55.0 | 锁定 Python 3.12，TestClient 与真实 Uvicorn |
| Gravitino | 1.3.1 固定镜像 | AMD64 Basic 认证、JDBC MySQL Catalog、REST RBAC。[官方 Catalog](https://gravitino.apache.org/docs/1.3.1/jdbc-mysql-catalog/) |
| 本地模型 | llama.cpp b12900 / Qwen2.5-0.5B Q4_K_M | SHA-256 固定，CPU 推理已验证，语义不足 |

上游参考：[Spark](https://spark.apache.org/docs/4.0.1/) · [Iceberg](https://iceberg.apache.org/releases/) · [JDBC Catalog](https://iceberg.apache.org/docs/1.10.1/jdbc/) · [Paimon](https://paimon.apache.org/docs/1.4/spark/quick-start/) · [MinIO](https://github.com/minio/minio/releases/tag/RELEASE.2025-09-07T16-13-09Z)
