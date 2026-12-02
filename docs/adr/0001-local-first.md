# ADR 0001 · JDBC Catalog 与两种独立执行后端

状态：MVP 已采纳。MinIO 提供真实 S3 API，Iceberg 使用 MySQL 支持的 JDBC Catalog 发布元数据指针。Spark 4.0 与 Iceberg 1.10 使用匹配的 Scala 2.13 二进制。备选 HadoopCatalog 依赖文件系统操作，在该实验中仅用于本地文件。REST Catalog 或独立 Metastore 会增加服务，应在单独的互操作性测试中验证。

快速测试无需 JVM。使用真实 Spark/Iceberg 验证存储行为，再针对两个容器依赖重复业务与金额对账门禁。Iceberg 持久化执行通过后才安装 Paimon。隔离网关引擎和格式扩展，避免依赖冲突。使用 uv 锁定 Python 依赖解析，在启动前验证 JAR 内容。

后果：MySQL 中断会同时影响源库、检查点及 Catalog。在该拓扑下，Docker 进程故障无法证明独立 Metastore 或 Spark Executor 故障转移。许可证选择仍由仓库所有者决定。
