# 技术选型

| 组件 | 职责与权衡 |
|---|---|
| Iceberg v2 | 稳定字段 ID、快照、乐观提交和独立物理元数据，便于独立预言机和文件检查。 |
| Paimon | 主键合并引擎暴露仅靠 Iceberg MERGE 无法证明的顺序语义；独立 JVM/classpath。 |
| Spark SQL | JDBC、分布式 SQL 对账与原生格式扩展；最小链路两个本地线程，集群故障另验。 |
| MySQL JDBC Catalog | 元数据提交权威；复用源服务器降低容器数，生产环境独立故障需独立 Catalog。 |
| MinIO S3 API | 验证真实对象协议，区分对象创建与 Catalog 原子提交；本地文件测试补充。 |
| Pytest / Allure | 独立夹具、标记筛选高成本用例、关联 SQL、快照与规则证据。 |
| Doris / Kyuubi / Gravitino | 分别负责外表查询、SQL 会话与引擎共享、metalake/catalog/namespace 治理；各自独立门禁。 |
| SQL DQ / 固定 AI Provider | 在数据侧计算差异，限制取证样本；确定性 AI 预言机与真实预测分开版本化。 |

[架构决策](adr/0001-local-first.md) · [版本矩阵](compatibility-matrix.md)
