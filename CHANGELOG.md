# 变更记录

## 尚未发布

* 建立确定性出行数据入湖、SQL 质量规则、恢复检查，以及能够生成证据的 Iceberg 和 Paimon 行为验证。
* 增加 CI 门禁、本地和容器执行模式、原始基准测量数据，以及离线 AI 评测基线。
* 复现 Spark 4.0.1 将 MySQL VARCHAR 元数据写入 Iceberg 时的失败。JDBC 投影保留字符串值，在 CTAS 前移除仅源端使用的长度元数据。
* 修正独立会话写入后 Catalog 读取陈旧导致的断言问题：在验证两次提交前刷新读取端。
* 增加第二阶段审计、真实 Doris 和 Kyuubi JDBC 配置、持久化 FastAPI 作业管理及 Python SDK。
* 增加双 Worker Spark Standalone 工作负载、事件日志，以及隔离的 Executor、Worker、Shuffle 恢复检查。
* 增加与检查点原子提交的快照清单（Snapshot Manifest）、真实事务触发器 CDC，以及 10K/100K/1M 源数据规模校准。
* 增加 Gravitino 治理配置、实验性用量计量，以及基于真实合成规则报告的可配置模型评测。
* 在 6fc544d4259a53c69ac818c88e187471b51f13e2 验证核心、第二阶段和容量工作负载，保留精确产物和 CI 溯源信息。增加经过校验的共享 JAR 与 Allure CLI 准备流程，应对 Maven 临时失败。
* 完成中文优先文档整理，将中文 README 设为项目默认首页，统一架构、测试、API、治理与证据文档的术语和导航。
