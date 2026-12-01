# 工程专题图示

以下以实际实现或历史独立验收为依据；图示不代表生产部署。

## 入湖与数仓分层

```mermaid
flowchart TD
  A["MySQL orders / trips / payments"] --> B["Spark JDBC"]
  B --> C["ODS 原始数据"]
  C --> D["DWD 有效订单"]
  D --> E["DWS 城市日 / 司机日"]
  E --> F["ADS 城市日运营指标"]
  D --> Q["独立业务对账"]
  F --> Q
```

流程由 pipeline.py 驱动，订单粒度为业务键，金额为整数分；DWD 左连接保留迟到维度。核对源 COUNT/SUM、各层汇总与 Golden。见 [数据流](data-flow.zh-CN.md)、[实现](../src/lakehouse_lab/pipeline.py)、[E2E](../tests/test_e2e.py)、[证据](evidence-index.md)。

## Iceberg 元数据与提交

```mermaid
flowchart TD
  C["JDBC Catalog 当前指针"] --> M["metadata JSON"]
  M --> S["Snapshot"]
  S --> L["Manifest List"]
  L --> F["Manifest File"]
  F --> D["数据 / 删除文件"]
```

Catalog 发布指针，文件位于 MinIO；独立会话仅见已提交快照。测试检查历史、实际文件、MOR 删除和竞争提交。[检查器](../src/lakehouse_lab/iceberg.py) · [存储测试](../tests/test_iceberg.py) · [事务测试](../tests/test_transactions.py)

```mermaid
sequenceDiagram
  participant W as Spark 写端
  participant O as 对象存储
  participant C as JDBC Catalog
  participant R as 独立读端
  W->>O: 写数据及元数据文件
  R->>C: 读取旧指针
  W->>C: 提交新元数据指针
  C-->>W: 提交成功
  R->>C: 刷新读取新指针
```

竞争提交可能失败；已写对象不等于数据已可见。检查快照和行值，未发布对象实验只清理测试生成对象。[事务测试](../tests/test_transactions.py)

## Paimon 合并引擎（独立文件实验）

```mermaid
flowchart TD
  I["主键及版本事件"] --> E["按测试表的 Merge Engine"]
  E --> D["去重 / 删除重建"]
  E --> P["部分更新保留未改字段"]
  E --> A["聚合累加"]
  D --> V["按快照核对"]
  P --> V
  A --> V
```

不同表配置分别验证，不是同一表同时执行三个引擎。运行 make paimon，检查重复、迟到、删除、并发与快照区间。[实现](../src/lakehouse_lab/paimon.py) · [测试](../tests/test_paimon.py) · [历史核心 CI](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768371)。

## 真实 Trigger CDC

```mermaid
sequenceDiagram
  participant M as MySQL 事务
  participant O as live_cdc_events
  participant S as Spark
  participant P as 发布清单与检查点
  M->>O: Trigger 写事件及加锁序号
  M-->>O: 提交后可见
  S->>O: 读取 low 到 high
  S->>S: 合并版本并重建派生表
  S->>P: 同事务发布清单和 seq
```

源事务回滚不产生可见事件。真实 CDC 使用独立槽位 2；binlog/GTID 仍规划。测试关注重复投递、回滚和失败重放。[实现](../src/lakehouse_lab/live_cdc.py) · [测试](../tests/test_live_cdc.py) · [原始证据](../evidence/live-cdc.json)

## Spark Standalone 与 FetchFailed（独立实验）

```mermaid
flowchart TD
  D["独立 Spark Driver"] --> M["Spark Master"]
  M --> A["Worker A / Executor"]
  M --> B["Worker B / Executor"]
  A --> S["Shuffle 中间结果"]
  B --> S
  S --> I["持久化 Iceberg"]
  I --> Q["20,000 行对账"]
```

实际双 Worker 使用独立 bridge 地址。严格 Shuffle 故障实验验证真实 FetchFailed 与 Stage 重试，而不只是容器重启。

```mermaid
sequenceDiagram
  participant T as 测试
  participant W as Worker
  participant S as Spark 调度器
  participant I as Iceberg
  T->>W: 临时移动实验 Shuffle index
  W-->>S: FetchFailed
  S->>W: 重算 Map / 重试 Stage
  S->>I: 完成持久化
  T->>I: 精确核对业务结果
```

仅影响本实验生成的文件。[测试](../tests/test_distributed.py) · [工作负载](../scripts/distributed_workload.py) · [事件证据](../evidence/distributed-shuffle-fetch.json)。

## Pytest 与 CI 门禁

```mermaid
flowchart TD
  R["需求与风险"] --> F["确定性夹具 / 负向控制"]
  F --> P["Pytest 按 marker 选后端"]
  P --> Q["SQL / 文件 / API / 事件断言"]
  Q --> J["JUnit / Allure / JSON"]
  J --> G["质量门禁"]
```

```mermaid
flowchart TD
  A["PR"] --> B["Ruff / mypy / unit / audit"]
  C["main / 工程分支或手动调度"] --> D["真实持久化与专项工作流"]
  B --> E["上传执行证据"]
  D --> E
```

快速 PR 不执行完整持久化；不同后端的结果不可混用。见 [测试策略](test-strategy.md)、[门禁](quality-gates.md)、[工作流](../.github/workflows/quality.yml)。

其他专题：[多表发布、跨引擎和恢复时序](phase2.md) · [API 状态机](api.md) · [元数据治理](governance.md) · [AI 评测](ai-evaluation.md)。
