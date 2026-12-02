# 技术选型与权衡

| 组件 | 职责 | 选型依据与权衡 |
|---|---|---|
| Iceberg v2 | 核心存储 | 稳定字段 ID、快照、乐观提交及独立物理元数据，支持独立正确性预期与实际文件检查。 |
| Paimon | 第二种湖格式 | 主键合并引擎可揭示单凭 Iceberg MERGE 无法建立的顺序敏感语义。使用独立 JVM/classpath。 |
| Spark SQL | 计算与断言 | 单个进程即可使用 JDBC、分布式 SQL 对账和原生表格式扩展。最小运行使用两个本地线程，集群故障恢复需单独测试。 |
| MySQL JDBC Catalog | 元数据提交权威 | 本地实验复用源库服务，减少容器数量。生产级分离及源库、Catalog 独立中断实验需另建 Catalog 服务。 |
| MinIO S3 API | 对象读写 | 验证真实对象存储协议，区分数据对象创建与 Catalog 原子提交。磁盘后端测试作为补充。 |
| Pytest / Allure | 测试编排与证据 | 通过独立 Fixture 隔离测试，Marker 选择高成本工作负载，输出将断言与原始 SQL、快照和每条规则证据关联。 |
| Doris / Kyuubi / Gravitino | 可选查询引擎 / SQL 网关 / 元数据治理 | Doris 读取外部表；Kyuubi 管理 SQL 会话与引擎共享；Gravitino 建模 Metalake、Catalog、Namespace。各自需要独立兼容性门禁。 |
| SQL 数据质量与固定 AI 提供方 | 对账和离线评测 | 在数据所在引擎中计算差异；限制样例证据数量。确定性 AI 预期和实际模型回答分别版本化。 |
