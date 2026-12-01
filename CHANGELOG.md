# 变更记录

## 尚未发布

* 引入确定性出行业务入湖、SQL 质量规则、恢复验证及可取证的 Iceberg/Paimon 契约。
* 增加 CI 门禁、本地及容器模式、原始基准测量、离线 AI 评测基线。
* 复现 Spark 4.0.1 将 MySQL VARCHAR 元数据写入 Iceberg 的失败；JDBC 投影保留字符串值并在 CTAS 前移除源库专属长度元数据。
* 独立会话写入后刷新读端，修复过期 Catalog 读取断言。
* 增加第二阶段审计、实际 Doris/Kyuubi JDBC、持久化 FastAPI 任务管理及 Python SDK。
* 增加双 Worker Spark Standalone、事件日志及独立 Executor/Worker/Shuffle 恢复。
* 增加与 Checkpoint 原子提交的快照清单、真实事务 Trigger CDC、10K/100K/1M 规模校准。
* 增加 Gravitino 治理、实验性用量计量及基于实际合成规则报告的可配置模型评测。
* 在 6fc544d4259a53c69ac818c88e187471b51f13e2 验证核心、第二阶段和规模任务；保留精确 Artifact 和 CI 来源。通过 SHA-256 校验的共享 JAR 与 Allure CLI 准备缓解 Maven 临时故障。
* 中文优先文档改造：保留英文首页入口、历史链接、原始证据和执行契约。
