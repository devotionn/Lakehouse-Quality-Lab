# 第二阶段工程审计

<a id="original-incident-and-regression"></a>

## 原始故障与回归

AMD64 完整工作负载最初在 MySQL 重启后失败：Iceberg JdbcCatalog 中 Connector/J 抛出 `Communications link failure` 和 `EOFException`。Driver 保留了重启前的连接池连接。修复停止旧 SparkContext，重建 Session/Catalog，在真实服务中断后对账业务键、金额、Checkpoint 与 Snapshot。

| 执行记录 | Commit | 结果 |
|---|---|---|
| [原始失败](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46609349156/job/142510254311) | 6725841bebfc388e093b3a03bc780e7e9c0a7cb2 | MySQL 重启后 JDBC 连接失效 |
| [完整套件回归](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46703800202/job/142844264811) | d9bda2fad10e86a68d089c563ba07151279751d0 | 已验证：smoke 1、核心 12、Paimon 5、两次服务中断及报告生成 |
| [main 完整套件回归](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46704866245/job/142848096915) | d4edf30b64c8e2c53837094370dfc85dfd669239 | 已验证 |
| [第二阶段首次启动](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46710190944) | d94140c93f9a0bfd5db947f198f63cc223bf1164 | 入湖前失败：Make 在 bootstrap 之前读取 .env |
| [第二次执行](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46710818627) | d4bc6162c309e0caa8f8911cb9c01d32c0422c03 | API 通过；Doris 2/3，epoch 表示差异；Kyuubi 超时格式错误；Standalone 输出权限及 Shuffle 失败 |
| [第三次执行](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46712237465) | 43febedeb5a3692e1f846f253afe42b2b98b90ea | Doris、HTTP API、Trigger CDC 通过；并发 Kyuubi 共用 Derby 目录；Spark Worker 共用主机地址，导致本地 Shuffle 读取混淆 |
| [第二阶段验收矩阵](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527) | e3a4843f03cb854b2155c41080aed43b4234d303 | 六项工作负载通过。Kyuubi 使用内存会话 Catalog 与外部 Iceberg；分布式服务使用独立 bridge 地址 |
| [Capacity](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652421) | e3a4843f03cb854b2155c41080aed43b4234d303 | 三种规模通过；此前 10K 重试解决 Maven 临时 HTTP 429 |
| [严格 Standalone 可靠性](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716172899/job/142888724684) | 1e0cf759f571fc2ca5f271ab7965af65de4dbf74 | 4 项通过。合成 Shuffle index 丢失产生真实 FetchFailed、Stage 重试及准确 Iceberg 持久化指标。同次总执行另有 Doris bootstrap HTTP 429，后续引入共享固定 JAR 准备。 |
| [第二阶段最终验收](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768752) | 6fc544d4259a53c69ac818c88e187471b51f13e2 | 六项服务任务通过并生成 Allure；同版本核心及容量工作流全绿。共享校验过的 Allure 包消除并行报告下载 404 失败。 |

使用 `make bootstrap`、`make up`、`make suite MODE=full` 和 `make report` 复现原核心范围。AMD64 持久化任务使用同套件。[核心 Allure/JUnit/JSON 证据](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46703800202#artifacts).

<a id="execution-and-evidence"></a>

## 执行命令与证据

`make bootstrap` 后，新开一次 Make 调用执行 `make up seed ingest`。每个可选工作负载在独立播种的 CI Runner 执行；API 真实首次入湖测试例外，需新卷仅执行 seed，参见 [API 说明](api.md)。

| 命令 | 实现 | 证据 |
|---|---|---|
| make doris | Compose doris 配置, tests/test_doris.py | artifacts/doris/junit.xml 与 JSON |
| make kyuubi | infra/kyuubi.Dockerfile, infra/GatewayContract.java, tests/test_kyuubi.py | artifacts/kyuubi/junit.xml 与 JDBC 断言 |
| make api-test | API + SDK, tests/test_api_live.py | artifacts/api-live.xml, api-live.json |
| make distributed | Master 与双 Worker 容器, tests/test_distributed.py | artifacts/distributed, 逐场景 Spark 事件日志 |
| make live-cdc | src/lakehouse_lab/live_cdc.py and tests/test_live_cdc.py | artifacts/live-cdc.xml, live-cdc.json |
| make manifest | src/lakehouse_lab/publication.py | current-publication.json |
| make capacity LAB_SIZE=10000 | 真实 JDBC 源、Iceberg 发布及计时查询；新数据卷 | artifacts/capacity/10000 |
| make governance | Gravitino Basic 认证、Catalog 发现及 RBAC | artifacts/governance |
| make ai-local | 校验固定的真实本地模型与回归比较 | artifacts/ai-real-v1.json and ai-real-v2.json |

[持久证据索引](evidence-index.md).

可选服务使用独立 profile。停止所有启用的 profile：
`docker compose --profile doris --profile kyuubi --profile distributed --profile governance down`.
Standalone 使用独立 Docker bridge 网络主机，防止 Block Manager 混淆 Worker 本地存储；仅 Master UI 绑定回环地址。

Shuffle 恢复包含两种契约：Worker 丢失使 Map 输出失效并可能主动重算；严格缺失索引实验临时移动当前测试应用生成的唯一 Shuffle index，要求实际 SparkListenerTaskEnd FetchFailed 和 Stage 重试，然后写入并核对 20,000 条 Iceberg 记录。均不触碰生成测试命名空间之外的仓库文件。此前证据显示 stage 3 attempt 0 两个 Reducer 失败，stage 2 attempt 1 重跑一个 Map，stage 3 attempt 1 成功。见保留的 [事件日志摘录](../evidence/distributed-shuffle-fetch.json).

<a id="cross-engine-read-path"></a>

## 跨引擎读取路径

```mermaid
flowchart TD
  W["Spark 写入"] --> C["MySQL JDBC Catalog"]
  W --> S["MinIO Iceberg 对象"]
  G["Kyuubi JDBC 网关"] --> E["Kyuubi Spark SQL 引擎"]
  D["Doris SQL 引擎"] --> C
  E --> C
  D --> S
  E --> S
  D --> R["类型化对账"]
  E --> R
```

Doris 4.1.5 JDBC Catalog 属于上游实验性功能；catalog_name 为写端 lab Catalog 标识符。跨引擎读取期间测试保持发布稳定。Kyuubi 为 JDBC CONNECTION 会话启动真实 Spark 应用。本地认证配置仅证明实验网关生命周期及会话隔离。[Doris 测试](../tests/test_doris.py) · [Kyuubi 测试](../tests/test_kyuubi.py)

<a id="snapshot-consistency-protocol"></a>

## 多表快照一致性协议

```mermaid
sequenceDiagram
  participant P as 发布者
  participant I as Iceberg
  participant M as MySQL 发布清单
  participant R as 消费者
  R->>M: 读取检查点与清单
  P->>I: 提交状态表及派生表
  Note over P,I: 中间逐表提交
  R->>I: 读取旧固定快照
  P->>M: 插入清单并推进检查点
  M-->>P: 原子事务提交
  R->>M: 读取新清单
  R->>I: 读取新固定快照
```

原子单元是 MySQL 指针事务。消费者使用返回的各表 snapshot ID 执行 VERSION AS OF；直接读 head 仍可能看到部分发布。历史快照需保留。早期无清单的部署在下一次更高水位成功发布后取得清单；旧检查点缺失清单时显式报错。[实现](../src/lakehouse_lab/publication.py) · [恢复测试](../tests/test_e2e.py)

<a id="recovery-sequence"></a>

## 故障恢复时序

```mermaid
sequenceDiagram
  participant T as 可靠性测试
  participant S as Spark 会话
  participant D as MySQL 服务
  T->>S: 重启前对账
  T->>D: 停止所属服务
  T->>D: 确认连接失败
  T->>D: 启动并等待健康
  T->>S: 停止旧会话
  T->>S: 创建新会话与 Catalog
  S->>D: 新 JDBC 连接
  T->>S: 重启后对账
```

图示对应 [chaos.py](../scripts/chaos.py)，验证真实端点不可达、恢复后业务键与金额一致；[原始恢复数据](../evidence/core-recovery.json)。
