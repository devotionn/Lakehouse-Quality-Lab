# ADR 0001｜JDBC Catalog 与两种独立执行后端

**状态：MVP 已接受。** MinIO 提供真实 S3 API；Iceberg 的 MySQL JDBC Catalog 发布元数据指针。Spark 4.0 与 Iceberg 1.10 使用匹配的 Scala 2.13 二进制。另一方案 HadoopCatalog 依赖文件系统操作，本实验仅用于本地文件。REST Catalog 或独立 Metastore 需要额外服务，应作为独立互操作测试。

无 JVM 时先运行快速测试；实际 Spark/Iceberg 执行存储契约，再用容器依赖复验业务与对账门禁。Iceberg 持久化验收通过后才安装 Paimon；网关和格式扩展采用独立 JVM/classpath 避免依赖冲突。uv 锁定 Python 依赖，启动前校验 JAR 字节。

**代价：** MySQL 中断同时影响源库、检查点和 Catalog；此拓扑的 Docker 进程故障不能证明独立 Metastore 或 Spark Executor 容错。许可证由仓库所有者决定。
