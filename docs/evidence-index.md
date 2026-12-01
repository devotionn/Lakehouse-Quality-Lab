# 实际执行证据索引

证据文件为 Actions Artifact 或本地模型执行的观测副本，均保留来源执行标识。原始内容不翻译。

<a id="final-acceptance-of-phase-2"></a>

## 第二阶段最终验收

已验收可执行版本： [6fc544d4259a53c69ac818c88e187471b51f13e2](https://github.com/devotionn/Lakehouse-Quality-Lab/commit/6fc544d4259a53c69ac818c88e187471b51f13e2).

| 工作流 | 结果 | 证据 |
|---|---|---|
| [核心回归](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768371) | 快速 34、AMD64 核心 12、Paimon 5、双服务中断、ARM64 核心 12 | [Allure/JUnit/JSON](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768371#artifacts) |
| [第二阶段集成](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768752) | 六项服务任务通过，11 个 Pytest 用例 | [Allure/JUnit/JSON + Spark Event Logs](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768752#artifacts) |
| [容量校准](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768738) | 10K、100K、1M 均通过真实入湖和重放 | [Raw timings + Event Logs](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768738#artifacts) |

[机器可读最终验收](../evidence/phase2-final-acceptance.json) 含各 Artifact 已验证 ZIP SHA-256、Job ID、准确 XML 数量、恢复测量、API 清单及严格 FetchFailed/Stage 重试证据。[保留 JUnit XML](../evidence/junit) 显示已选用例无失败、错误或跳过。去重后 34 + 12 + 5 + 11 = 62；ARM64 重复核心，smoke 重复执行。

最终容量观测（秒，独立 4-vCPU CI 主机）：

| 订单 | 播种 | 真实 JDBC 全量 | 重放 | 首次查询 | 原始文件 |
|---:|---:|---:|---:|---:|---|
| 10,000 | 0.410 | 8.230 | 2.810 | 0.107 | [Final 10K](../evidence/capacity-final-10000.json) |
| 100,000 | 4.745 | 11.673 | 3.460 | 0.162 | [Final 100K](../evidence/capacity-final-100000.json) |
| 1,000,000 | 32.122 | 17.584 | 5.169 | 0.169 | [Final 1M](../evidence/capacity-final-1000000.json) |

每项查询仅三次观测，P95/P99 仅为描述性统计。全量时间不包含独立计时的 MySQL 播种；不宣称生产吞吐或受控冷缓存。

<a id="earlier-regressions-and-independent-runs"></a>

## 历史回归与独立执行

| 范围 | 执行记录 | 保留证据 |
|---|---|---|
| 故障回归 | [46703800202](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46703800202), d9bda2fad10e86a68d089c563ba07151279751d0 | [MySQL/MinIO 恢复前后](../evidence/core-recovery.json) |
| 完整套件与 ARM64 核心 | [46713652267](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652267), e3a4843f03cb854b2155c41080aed43b4234d303 | persistence-results-amd64 / arm64 中的 Allure HTML、JUnit 与 JSON |
| Doris | [3 项通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688408) | [Orders](../evidence/doris-orders.json), [types](../evidence/doris-types.json), [timeout](../evidence/doris-timeout.json) |
| Kyuubi | [1 个 Pytest、11 项 JDBC 检查](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688065) | [JDBC](../evidence/kyuubi-jdbc.json), [lifecycle](../evidence/kyuubi-lifecycle.json) |
| API | [1 个真实 HTTP 测试](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688213) | [实际 API 任务与超时](../evidence/api-live.json) |
| API 真实发布 | [1 个强化真实 HTTP 测试](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716873648/job/142891397058), f596faf3ca31142e860fe3bd6bec12d5379647b2 | [真实首次全量及重放至 4/6](../evidence/api-real-ingest-replay.json) |
| Standalone | [3 个恢复用例](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688324) | [Executor](../evidence/distributed-executor.json), [worker](../evidence/distributed-worker.json), [shuffle](../evidence/distributed-shuffle.json) |
| Standalone FetchFailed | [4 个恢复用例](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716172899/job/142888724684), 1e0cf759f571fc2ca5f271ab7965af65de4dbf74 | [FetchFailed 事件、Stage 重试和精确持久化指标](../evidence/distributed-shuffle-fetch.json) |
| Trigger CDC / 发布 | [1 项通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688432) | [实际源数据与 Iceberg 发布](../evidence/live-cdc.json) |
| Gravitino | [1 项通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879687554) | [Schema、RBAC 与用量](../evidence/metadata-governance.json) |

[第二阶段 Artifact](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527#artifacts) 包括 JUnit XML、JSON 与 Allure；Standalone 另有原始 Spark Event Logs。

<a id="capacity-calibration"></a>

## 容量校准

各任务执行三次聚合和三次 JOIN 查询、真实 JDBC 源播种/全量及 Mock 重放。CI 使用不同 4-vCPU 主机型号。Spark Driver 堆 1 GiB、local[2]、MySQL 768 MiB、MinIO 640 MiB。未清理 OS 与对象缓存，首次查询在入湖后，重复查询复用 JVM。

| 订单 | 播种（秒） | 全量（秒） | 重放（秒） | 首次查询（秒） | 原始测量 |
|---:|---:|---:|---:|---:|---|
| 10,000 | 0.620 | 12.104 | 3.491 | 0.193 | [10000](../evidence/capacity-10000.json) |
| 100,000 | 5.271 | 12.449 | 4.161 | 0.192 | [100000](../evidence/capacity-100000-rerun.json) |
| 1,000,000 | 32.183 | 17.578 | 5.106 | 0.178 | [1000000](../evidence/capacity-1000000-rerun.json) |

[完整容量矩阵及事件日志](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652421#artifacts).
此前独立执行： [100K](../evidence/capacity-100000.json) 与
[1M](../evidence/capacity-1000000.json). 三次观测的百分位数仅作描述。

<a id="local-real-ai"></a>

## 本地真实 AI

[实测 DQ Gold](../evidence/ai-observed-gold.json) ·
[Qwen JSON-only 基线](../evidence/ai-real-v1.json) ·
[Qwen Schema 约束版本](../evidence/ai-real-v2.json).
保留预测、Token 数与延迟。模型语义质量仍不足。Linux AMD64 使用 `make ai-local` 复现。
