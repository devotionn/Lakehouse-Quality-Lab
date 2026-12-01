# 实现与验收状态

**历史已验收可执行版本：** 6fc544d4259a53c69ac818c88e187471b51f13e2。三组工作流在此版本通过：[核心](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768371)、[第二阶段](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768752)、[容量](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768738)。62 个不重复的选定 Pytest 用例通过，见 [原始验收 JSON](../evidence/phase2-final-acceptance.json)。真实本地 AI 推理已执行，语义质量未通过。

| 范围 | 状态与边界 |
|---|---|
| MySQL → Spark → Iceberg/MinIO | 已验证：[独立读取、对象与对账](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46607858667) |
| ARM64 核心 | 已验证：[Linux ARM64](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46609349156/job/142510254846) |
| Paimon | 五项 Spark 测试：追加、并发、去重、部分更新、聚合、压缩及快照区间重放 |
| AI Provider | 固定评测器与真实 Qwen 0.5B CPU 执行已验证；语义质量仍实验性，[V1/V2](ai-evaluation.md) |
| 可靠性 | 本地服务重启已验证，[AMD64 Full Suite](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46703800202/job/142844264811)，MySQL/MinIO 中断与恢复对账 |
| Doris | 已验证、上游 Catalog 实验性；[3 项通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688408)，1,000 单全字段、3 并发会话、NULL/Decimal/DATE/epoch、刷新、演进、实际超时 |
| Kyuubi | [JDBC 11 项检查与引擎终止](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688065)，两个 CONNECTION 引擎使用真实 Catalog |
| API/SDK | 单监督者范围已验证，[真实 TCP HTTP/CLI](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716873648/job/142891397058)，新卷首次入湖、重放 4/6、七条规则、超时重跑 |
| 分布式故障 | [4 项通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716172899/job/142888724684)：Executor/Worker/Shuffle map 丢失、实际 FetchFailed、Stage 重试及 20,000 行对账；[事件证据](../evidence/distributed-shuffle-fetch.json) |
| 多表业务发布 | [核心矩阵](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652267) 验证部分提交时读旧快照、重试后切换指针；清单感知的快照回收仍规划 |
| 事务 CDC | [真实 MySQL Trigger](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688432)：回滚、I/U/D/I、重复投递、失败恢复；binlog/GTID 尚未实现 |
| 容量 | [10K/100K/1M](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652421) 实际 JDBC 入湖、重放、对账；OS 缓存未控制 |
| 元数据治理 | [Gravitino Basic 认证、RBAC](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879687554)，发现、Schema 同步、跨 metalake 拒绝；物理存储隔离尚未实现 |
| 计量 | 实验性，实测请求延迟及假设费率；未知 bytes 为 null |
| 分布式网络/磁盘故障、binlog CDC | 规划 |

[证据索引](evidence-index.md) 保留执行版本、Run、Job、Artifact ID。以上不等于当前文档分支已经完成回归。
