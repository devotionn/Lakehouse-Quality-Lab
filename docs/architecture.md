# 湖仓工程架构

## 已实现的核心链路

```mermaid
flowchart TD
  G["确定性业务记录"] --> M["MySQL 源表与 Mock Outbox"]
  G --> O["Golden 测试预言机"]
  M --> S["Spark JDBC 读取"]
  S --> I["Iceberg 表提交"]
  I --> C["MySQL JDBC Catalog"]
  I --> F["MinIO 元数据与数据对象"]
  I --> D["DWD / DWS / ADS 发布"]
  D --> W["单调源偏移 Checkpoint"]
  C --> Q["独立 Spark SQL 读进程"]
  F --> Q
  Q --> R["Pytest / SQL 对账"]
  O --> R
```

**流程：** MySQL 保存业务源表、模拟 CDC Outbox、检查点和 Iceberg Catalog 指针。MinIO 保存元数据 JSON、Manifest List、Manifest、数据和删除文件。JDBC Catalog 管理指针发布，不依赖文件系统 rename 的原子性。本地文件实验使用不同 Catalog、后端及证据标签。

**数据：** 每个订单对应一个行程、一笔支付；ODS 保留原始输入，DWD 保存有效订单并关联行程，迟到事实保留可空维度，DWS 按城市日/司机日汇总，ADS 读取城市日汇总。均为物理 Iceberg 表。源订单实付金额由订单状态决定，独立规则与支付源表核对。

**实现：** 发布者持有 MySQL advisory lock 串行全量与重放。窗口为 (low, high]，逻辑版本决定业务键胜出事件，墓碑防止旧事件复活。逐表提交后，在同一个 MySQL 事务插入快照清单并更新检查点。重试重建下游表。直接读 head 可能看到混合阶段；一致消费须按清单使用 VERSION AS OF。

全量期间源夹具冻结；Mock Outbox 要求已提交偏移持久且单调。可选 live-order adapter 通过 MySQL Trigger 和加锁序号行捕获真实提交至独立 Outbox。通用 binlog/GTID 仍为规划。首次检查点前可重启；同一已成功播种的全量调用复用发布。

**质量与证据：** [pipeline.py](../src/lakehouse_lab/pipeline.py)、[publication.py](../src/lakehouse_lab/publication.py)、[test_e2e.py](../tests/test_e2e.py)、[真实核心 CI](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768371)。

<a id="phase-2-deployment-boundaries"></a>

## 第二阶段独立实验边界

```mermaid
flowchart TD
  A["FastAPI / SDK"] --> J["SQLite 单监督者"]
  J --> W["Spark CLI 写入"]
  M["MySQL 事务源"] --> W
  W --> C["JDBC Catalog 与发布清单"]
  W --> O["MinIO Iceberg 存储"]
  C --> R["Spark / Doris / Kyuubi 查询"]
  O --> R
  M --> G["Gravitino 元数据 API"]
  W --> Q["质量规则 JSON"]
  Q --> AI["AI 评测"]
```

Compose distributed profile 使用真实 Spark Master 与两个独立 Worker、独立 Driver 应用及 artifacts/distributed。其他可选 profile 分别提供 Doris 查询、Kyuubi 网关及 Gravitino 源端治理。图中服务是独立已验收实验，不代表所有服务同时生产部署。参见 [Phase 2 图示与命令](phase2.md)、[ADR](adr/0001-local-first.md)、[测试矩阵](test-strategy.md)。
