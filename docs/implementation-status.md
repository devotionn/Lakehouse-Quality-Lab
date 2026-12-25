# 实现状态与执行台账

**第二阶段实际通过验收的代码版本：** 6fc544d4259a53c69ac818c88e187471b51f13e2。
该版本的三组工作流均通过：[核心回归](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768371)、[第二阶段集成](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768752)、[容量校准](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768738)。
所选套件共有 62 个去重后的 Pytest 用例通过，参见 [最终验收 JSON](../evidence/phase2-final-acceptance.json)。
AI 评测器已使用真实本地模型执行推理，但未通过语义质量门禁，这仍是明确的能力限制。

| 能力 | 状态 | 证据与边界 |
|---|---|---|
| MySQL → Spark → Iceberg / MinIO | 已验证 | [独立读取端、对象检查与集成执行](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46607858667) |
| ARM64 核心 | 已验证 | [Linux ARM64 作业](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46609349156/job/142510254846) |
| Paimon | 五项 Spark 测试已验证 | 追加、并发、去重、部分更新、聚合、压缩及快照区间重放。 |
| AI 模型提供方 | 执行已验证 / 质量实验性 | 固定提供方评测器与真实 Qwen 0.5B 本地 CPU 模型。[V1、V2 证据](ai-evaluation.md)，模型质量门禁尚未通过。 |
| 可靠性 | 已验证（本地服务重启） | [AMD64 全量套件](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46703800202/job/142844264811)执行 MySQL 和 MinIO 中断并在恢复后对账。 |
| Doris | 已验证 / 上游 Catalog 为实验性 | [3 项测试通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688408)。1,000 笔订单的完整字段、3 个并发会话、NULL/Decimal/DATE/epoch、刷新与演进、实际超时。 |
| Kyuubi | 已验证 | [JDBC 行为验证通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688065)，11 项检查及引擎进程终止。两个 CONNECTION 级引擎使用真实 Iceberg Catalog。 |
| 管理 API 与 SDK | 已验证 | 单元行为验证及 [真实 TCP HTTP/CLI 执行](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716873648/job/142891397058)，包括新数据卷首次入湖、回放至 4 和 6、七条质量规则、超时和重跑。仅限本地单 Supervisor。 |
| 分布式故障 | Executor、Worker、Shuffle Map 丢失及实际 Fetch 失败已验证 | [4 项通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716172899/job/142888724684)。实际任务尝试次数增加、FetchFailed 事件、Stage 重试，并对账 20,000 条记录。[事件日志证据](../evidence/distributed-shuffle-fetch.json)。 |
| 原子业务发布 | 已验证 | [核心矩阵通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652267)，部分发布时读取旧快照，重试后得到新指针。感知 Manifest 的快照过期机制仍为计划项。 |
| 事务 CDC | 已验证 / 实验适配器 | [真实 MySQL 触发器](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688432)，验证回滚、I/U/D/I、重复投递及故障恢复。Binlog/GTID 仍为计划项。 |
| 容量矩阵 | 合成源数据已验证 | [三档规模](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652421) 10K/100K/1M 均通过真实 JDBC 入湖、回放和对账。未控制操作系统缓存。 |
| 元数据治理 | 元数据授权已验证 | [Gravitino Basic 认证及角色检查](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879687554)，元数据发现、Schema 同步、拒绝跨 Metalake 访问。租户物理存储隔离仍为计划项。 |
| 用量计量 | 实验性 | 使用观测请求时延和明确的假设费率；未知字节数为 null。 |
| 分布式网络及磁盘故障、Binlog CDC | 已规划 | 待扩展工作。 |

[持久化证据索引](evidence-index.md)关联准确的执行记录与保留的观测数据，包括 Commit、Run、Job 和 Artifact 标识。

## AI 引用召回扩展（2026-12-26，本地执行）

基于 main `65ae28d` 新增最终引用的微平均相关证据召回和缺失诊断。
离线 mock 与实际 SQL 观测 Gold 的 mock 路径已本地执行；原真实模型能力限制保持不变。
详见 [指标规范与回归](ai-evaluation.md#引用证据召回率ai-01) 和
[本轮证据](../evidence/citation-recall/README.md)。本轮未重跑外部湖仓持久化集成矩阵。

### AI-01 第一轮独立审核修复

在 PR #3 的 eb1e4ac 基线上独立复现审核附件 2 failed / 2 passed；
修复显式 null 预测文件回退、外部对象引用污染、Gold 契约缺口及相邻 Provider/Baseline 边界。
历史模型 V1/V2 仅离线回放，未重跑外部模型或持久化服务。
见 [独立审核执行证据](../evidence/citation-recall/review-round-1/README.md)。
