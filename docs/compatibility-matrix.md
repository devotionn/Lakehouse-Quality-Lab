# 版本兼容性矩阵

| 组件 | 配置版本 | 运行证据 |
|---|---|---|
| Spark / Scala / Iceberg | 4.0.1 / 2.13 / 1.10.1 | Spark local[2]、文件与 MySQL JDBC Catalog，真实数据及元数据读写 |
| MySQL / Connector/J | 8.4.6 / 9.4.0 | AMD64 与 ARM64 Linux CI 中的 MySQL 源库和 Iceberg Catalog |
| MinIO | RELEASE.2025-09-07T16-13-09Z | 源码构建容器，S3FileIO 读写 |
| Paimon | 1.4.2 Spark 4.0 Scala 2.13 runtime | 独立文件系统 Catalog；AMD64 上的 Spark 合并引擎行为验证 |
| Python / Java | Python 3.12、Java 21 | CI 使用该版本。锁文件允许 Python 3.11，但实际执行未验证 |
| Doris | 4.1.5 all-in-one，固定镜像摘要 | 外部 JDBC Catalog 与 MinIO；首次带类型对账因 epoch 表示差异而失败。[官方文档](https://doris.apache.org/docs/4.x/lakehouse/metastores/iceberg-jdbc/) |
| Kyuubi | 1.12.0，Spark 4.0.1 Java 17 镜像 | Java JDBC shaded 1.12.0；AMD64 网关二进制。[发布说明](https://kyuubi.apache.org/release/1.12.0.html) |
| Spark Standalone | 4.0.1 Scala 2.13，Java 17 固定镜像 | Docker 桥接网络配置，两个独立公布地址的 Worker；[Standalone 指南](https://spark.apache.org/docs/4.0.1/spark-standalone.html) |
| FastAPI / HTTPX / Uvicorn | 0.165.0 / 0.29.0 / 0.55.0 | Python 3.12 与固定依赖、TestClient 和真实 Uvicorn |
| Gravitino | 1.3.1，固定镜像 | AMD64 已验证 Basic 认证用户、JDBC MySQL Catalog、REST 元数据 RBAC。[官方 Catalog 文档](https://gravitino.apache.org/docs/1.3.1/jdbc-mysql-catalog/) |
| 本地真实模型 | llama.cpp b12900 / Qwen2.5-0.5B Q4_K_M | 两者均固定 SHA-256。CPU 推理已验证，模型语义质量不足 |

上游参考：[Spark](https://spark.apache.org/docs/4.0.1/)、[Iceberg 发布](https://iceberg.apache.org/releases/)、[JDBC Catalog](https://iceberg.apache.org/docs/1.10.1/jdbc/)、[Paimon 运行时矩阵](https://paimon.apache.org/docs/1.4/spark/quick-start/)、[MinIO 源码发布](https://github.com/minio/minio/releases/tag/RELEASE.2025-09-07T16-13-09Z)。
