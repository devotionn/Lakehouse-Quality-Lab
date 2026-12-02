# 系统架构与数据提交边界

```mermaid
flowchart TD
  G["确定性合成记录"] --> M["MySQL 源库及模拟 Outbox"]
  G --> O["独立预期数据 Oracle"]
  M --> S["Spark JDBC 读取"]
  S --> I["Iceberg 表提交"]
  I --> C["MySQL JDBC Catalog"]
  I --> F["MinIO 元数据与数据对象"]
  M --> W["单调递增源偏移"]
  I --> D["DWD、DWS、ADS 发布"]
  D --> W
  C --> Q["独立 Spark SQL 读取端"]
  F --> Q
  Q --> R["Pytest 与 SQL 对账"]
  O --> R
```

MySQL 存储源业务表、模拟 CDC Outbox、发布者检查点和 Iceberg Catalog 的指针表。MinIO 存储元数据 JSON、Manifest List、Manifest、数据文件和删除文件。JDBC Catalog 负责发布指针，不依赖文件系统重命名语义。独立的本地文件测试使用不同的 Catalog、后端与证据标记。

每笔源订单关联一次行程及一笔支付。ODS 保留原始输入；DWD 保留有效订单并关联行程维度，迟到数据允许维度为空；DWS 计算城市日和司机日汇总；ADS 读取城市日汇总。这些都是物理 Iceberg 表。源订单的实付金额由其状态决定，独立质量规则将该金额与支付源表进行对账。

发布者持有 MySQL 命名锁，将全量装载和回放串行化。源 Outbox 窗口为 (low, high]，按逻辑版本选择每个业务键的生效事件，墓碑记录防止已删除旧数据复活。发布过程逐表提交，最后在同一个 MySQL 事务中插入快照清单并推进检查点。重试会重建下游表。运行中直接读取各表最新快照可能看到不同发布阶段；要求同一业务时点的读取端应根据 Manifest 中每张表的快照 ID 使用 `VERSION AS OF` 读取。

全量装载期间冻结源样本。模拟 Outbox 要求提交偏移可持久化且单调递增。可选的真实订单适配器使用 MySQL 触发器和锁定的序号记录，将真实已提交变更捕获到独立 Outbox。通用 Binlog/GTID 捕获仍在规划中。全量装载可在首次检查点提交前重启；重复执行已成功的全量命令会复用相同种子的既有发布。

## 第二阶段部署边界

```mermaid
flowchart TD
  A["FastAPI + SDK"] --> J["SQLite 作业管理器"]
  J --> W["Spark CLI 写入端"]
  M["MySQL 事务源"] --> W
  W --> C["JDBC Catalog + Manifest"]
  W --> O["MinIO Iceberg 存储"]
  C --> R["Spark / Doris / Kyuubi 读取"]
  O --> R
  M --> G["Gravitino 元数据 API"]
  W --> Q["质量 JSON 证据"]
  Q --> AI["AI 评测"]
```

Compose 分布式配置运行真实 Spark Master 和两个独立 Worker，采用单独的 Driver 应用及 `artifacts/distributed` 证据目录。其他可选配置分别增加 Doris 查询引擎、Kyuubi 网关或 Gravitino 源端元数据 Catalog。参见 [跨引擎架构和恢复时序图](phase2.md)。

参见 [架构决策记录](adr/0001-local-first.md) 和 [测试矩阵](test-strategy.md)。
