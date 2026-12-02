# 第二阶段工程审计与验收

## 原始故障与回归验证

AMD64 全量工作负载最初在 MySQL 重启后失败，Iceberg JdbcCatalog 内的 Connector/J 抛出 `Communications link failure` 和 `EOFException`。原因是 Driver 保留了重启前连接池中的失效连接。修复方式为停止旧 SparkContext，建立新会话及 Catalog，并在真实服务中断恢复后对账业务键、金额、检查点和快照。

| 执行记录 | Commit | 结果 |
|---|---|---|
| [原始失败](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46609349156/job/142510254311) | 6725841bebfc388e093b3a03bc780e7e9c0a7cb2 | MySQL 重启，JDBC 连接失效 |
| [全量套件回归](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46703800202/job/142844264811) | d9bda2fad10e86a68d089c563ba07151279751d0 | 已验证：冒烟 1 项、核心 12 项、Paimon 5 项、两处中断并生成报告 |
| [main 全量套件回归](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46704866245/job/142848096915) | d4edf30b64c8e2c53837094370dfc85dfd669239 | 已验证 |
| [第二阶段首次配置](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46710190944) | d94140c93f9a0bfd5db947f198f63cc223bf1164 | 入湖前失败：Make 在 Bootstrap 前解析 .env |
| [第二次执行](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46710818627) | d4bc6162c309e0caa8f8911cb9c01d32c0422c03 | API 已验证；Doris 2/3，通过项之外存在 epoch 表示差异；Kyuubi 超时格式无效；Standalone 输出权限及 Shuffle 失败 |
| [第三次执行](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46712237465) | 43febedeb5a3692e1f846f253afe42b2b98b90ea | Doris、HTTP API、Trigger CDC 通过；并发 Kyuubi 使用同一内嵌 Derby 目录；Spark Worker 共享宿主地址，影响本地 Shuffle 读取判断 |
| [第二阶段通过矩阵](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527) | e3a4843f03cb854b2155c41080aed43b4234d303 | 六组工作负载全部通过。Kyuubi 使用内存会话 Catalog 与外部 Iceberg；分布式服务使用各自独立的桥接网络地址 |
| [容量校准](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652421) | e3a4843f03cb854b2155c41080aed43b4234d303 | 三档数据规模均通过；较早的 10K 重试解决 Maven 临时 HTTP 429 |
| [严格 Standalone 可靠性](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716172899/job/142888724684) | 1e0cf759f571fc2ca5f271ab7965af65de4dbf74 | 4 项通过。合成 Shuffle 索引丢失产生真实 FetchFailed 事件、Stage 重试及准确的 Iceberg 持久化合计。同一总执行另有 Doris Bootstrap HTTP 429，随后引入共享固定 JAR 准备流程。 |
| [第二阶段最终验收](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768752) | 6fc544d4259a53c69ac818c88e187471b51f13e2 | 六个服务作业全部通过并生成 Allure，同版本的核心与容量工作流也成功。共享经验证的 Allure 归档消除了并行报告下载 HTTP 404 失败。 |

依次执行 `make bootstrap`、`make up`、`make suite MODE=full` 和 `make report` 复现原始核心范围。AMD64 持久化作业调用相同套件。[核心 Allure/JUnit/JSON 证据](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46703800202#artifacts)。

## 执行方式与证据路径

执行 `make bootstrap` 后，另起一次 Make 调用执行 `make up seed ingest`。每个可选工作负载在独立 seed 的 CI Runner 中运行；API 真实入湖测试需按 [API 文档](api.md) 使用尚未 ingest 的全新数据卷。

| 执行目标 | 实现 | 证据 |
|---|---|---|
| make doris | Compose doris 配置、tests/test_doris.py | artifacts/doris/junit.xml 与 JSON |
| make kyuubi | infra/kyuubi.Dockerfile、infra/GatewayContract.java、tests/test_kyuubi.py | artifacts/kyuubi/junit.xml 与 JDBC 断言 |
| make api-test | API + SDK、tests/test_api_live.py | artifacts/api-live.xml、api-live.json |
| make distributed | Master 和两个 Worker 容器、tests/test_distributed.py | artifacts/distributed，各场景 Spark 事件日志 |
| make live-cdc | src/lakehouse_lab/live_cdc.py 与 tests/test_live_cdc.py | artifacts/live-cdc.xml、live-cdc.json |
| make manifest | src/lakehouse_lab/publication.py | current-publication.json |
| make capacity LAB_SIZE=10000 | 真实 JDBC 源库、Iceberg 发布及计时查询；全新数据卷 | artifacts/capacity/10000 |
| make governance | Gravitino Basic 认证、Catalog 发现及 RBAC | artifacts/governance |
| make ai-local | 固定校验和的真实本地模型及回归比较 | artifacts/ai-real-v1.json 与 ai-real-v2.json |

[阅读持久化证据索引](evidence-index.md)。

可选服务拥有独立 Profile。使用 `docker compose --profile doris --profile kyuubi --profile distributed --profile governance down` 停止所有活动配置。Standalone 拓扑使用独立 Docker 桥接网络主机地址，避免 BlockManager 混淆 Worker 本地存储；仅 Master UI 绑定本地回环地址。

Shuffle 恢复工作负载包含两种行为验证。Worker 丢失使 Map 输出失效，可主动重算。严格索引缺失实验在活动测试应用中模拟生成的单个 Shuffle 索引丢失，要求出现真实 SparkListenerTaskEnd FetchFailed 事件和 Stage 重试，随后写入并验证 20,000 条 Iceberg 记录。两种实验均不触及生成测试命名空间之外的仓库文件。此前证据显示 Stage 3 attempt 0 的两个 Reducer 均失败，Stage 2 attempt 1 重放一个 Map 任务，Stage 3 attempt 1 成功。参见保留的 [事件日志摘录](../evidence/distributed-shuffle-fetch.json)。

## 跨引擎读取链路

```mermaid
flowchart TD
  W["Spark 写入端"] --> C["MySQL JDBC Catalog"]
  W --> S["MinIO Iceberg 对象"]
  G["Kyuubi JDBC 网关"] --> E["Kyuubi Spark SQL 引擎"]
  D["Doris SQL 引擎"] --> C
  E --> C
  D --> S
  E --> S
  D --> R["带类型对账"]
  E --> R
```

Doris 4.1.5 的 JDBC Catalog 支持在上游仍为实验性。其 catalog_name 对应写入端 lab Catalog 标识。测试在跨引擎读取期间保持发布稳定。Kyuubi 为 JDBC CONNECTION 级会话启动真实 Spark 应用；本地认证配置仅证明实验性网关生命周期与会话隔离。

## 快照一致性协议

```mermaid
sequenceDiagram
  participant P as 发布者
  participant I as Iceberg
  participant M as MySQL Manifest
  participant R as 消费者
  R->>M: 读取检查点和 Manifest
  P->>I: 提交状态表与派生表
  Note over P,I: 各表的中间提交
  R->>I: 读取之前固定的快照
  P->>M: 插入 Manifest 并推进检查点
  M-->>P: 原子事务提交
  R->>M: 读取新 Manifest
  R->>I: 读取新固定快照
```

原子单元是 MySQL 指针事务。消费者使用每张表返回的快照 ID 通过 `VERSION AS OF` 查询；直接读取最新快照仍可能看到部分发布。历史快照需要保留。已有 Manifest 机制之前的部署，在下一次使用更高水位且成功的发布时获得 Manifest；旧检查点缺少 Manifest 时明确返回查找错误。

<a id="recovery-sequence"></a>

## 故障恢复时序

```mermaid
sequenceDiagram
  participant T as 可靠性测试
  participant S as Spark 会话
  participant D as MySQL 服务
  T->>S: 重启前对账
  T->>D: 停止受控服务
  T->>D: 确认连接失败
  T->>D: 启动并等待健康
  T->>S: 停止旧会话
  T->>S: 建立新会话与 Catalog
  S->>D: 新建 JDBC 连接
  T->>S: 重启后对账
```
