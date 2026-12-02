# 真实执行证据索引

证据文件来自成功的 GitHub Actions 执行产物或本地真实模型运行的观测记录。每份证据均保留来源执行标识。

## 第二阶段最终验收

实际验证的代码版本：[6fc544d4259a53c69ac818c88e187471b51f13e2](https://github.com/devotionn/Lakehouse-Quality-Lab/commit/6fc544d4259a53c69ac818c88e187471b51f13e2)。

| 工作流 | 结果 | 证据 |
|---|---|---|
| [核心回归](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768371) | 快速 34 项、AMD64 核心 12 项、Paimon 5 项、双服务中断、ARM64 核心 12 项 | [Allure/JUnit/JSON](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768371#artifacts) |
| [第二阶段集成](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768752) | 六个服务作业全部成功，11 个 Pytest 用例 | [Allure/JUnit/JSON 与 Spark 事件日志](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768752#artifacts) |
| [容量校准](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768738) | 10K、100K、1M 均通过实际入湖和回放 | [原始耗时及事件日志](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768738#artifacts) |

[机器可读的最终验收记录](../evidence/phase2-final-acceptance.json) 包含每份产物经验证的 ZIP SHA-256、Job ID、准确 XML 计数、真实恢复测量、API Manifest、严格 FetchFailed 及 Stage 重试证据。
[留存的 JUnit XML](../evidence/junit) 证明所执行的选定用例中无失败、错误或跳过。去重后用例数为 34 + 12 + 5 + 11 = 62；ARM64 重复核心用例，冒烟测试也重复执行。

最终容量观测（单位：秒，独立的 4 vCPU CI 主机）：

| 订单量 | Seed | 实际 JDBC 全量装载 | 回放 | 首次查询 | 原始文件 |
|---:|---:|---:|---:|---:|---|
| 10,000 | 0.410 | 8.230 | 2.810 | 0.107 | [最终 10K](../evidence/capacity-final-10000.json) |
| 100,000 | 4.745 | 11.673 | 3.460 | 0.162 | [最终 100K](../evidence/capacity-final-100000.json) |
| 1,000,000 | 32.122 | 17.584 | 5.169 | 0.169 | [最终 1M](../evidence/capacity-final-1000000.json) |

每项查询只有三次观测，因此 P95/P99 仅作描述性参考。全量装载耗时不包含单独计时的 MySQL Seed；不据此宣称生产吞吐能力或受控冷缓存表现。

## 早期回归与独立执行

| 能力 | 执行记录 | 留存证据 |
|---|---|---|
| 事故回归 | [46703800202](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46703800202)，d9bda2fad10e86a68d089c563ba07151279751d0 | [MySQL/MinIO 故障前后](../evidence/core-recovery.json) |
| 全量及 ARM64 核心 | [46713652267](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652267)，e3a4843f03cb854b2155c41080aed43b4234d303 | persistence-results-amd64 和 persistence-results-arm64 中的 Allure HTML、JUnit 及 JSON |
| Doris | [3 项通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688408) | [订单](../evidence/doris-orders.json)、[类型](../evidence/doris-types.json)、[超时](../evidence/doris-timeout.json) |
| Kyuubi | [1 个 Pytest、11 项 JDBC 检查](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688065) | [JDBC](../evidence/kyuubi-jdbc.json)、[生命周期](../evidence/kyuubi-lifecycle.json) |
| API | [1 个真实 HTTP 测试](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688213) | [真实 API 作业与超时](../evidence/api-live.json) |
| API 真实发布 | [1 个增强真实 HTTP 测试](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716873648/job/142891397058)，f596faf3ca31142e860fe3bd6bec12d5379647b2 | [实际首次全量装载与回放至 4/6](../evidence/api-real-ingest-replay.json) |
| Standalone | [3 个恢复测试](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688324) | [Executor](../evidence/distributed-executor.json)、[Worker](../evidence/distributed-worker.json)、[Shuffle](../evidence/distributed-shuffle.json) |
| Standalone FetchFailed | [4 个恢复测试](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46716172899/job/142888724684)，1e0cf759f571fc2ca5f271ab7965af65de4dbf74 | [FetchFailed 事件、Stage 重试及准确的持久化合计](../evidence/distributed-shuffle-fetch.json) |
| Trigger CDC / 发布 | [1 项通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879688432) | [精确源数据与 Iceberg 发布](../evidence/live-cdc.json) |
| Gravitino | [1 项通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879687554) | [Schema、RBAC 与用量](../evidence/metadata-governance.json) |

[第二阶段执行产物](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527#artifacts) 包括 JUnit XML、JSON 及 Allure；Standalone 产物另含原始 Spark 事件日志。

## 容量校准

每个作业执行三次聚合和三次 Join 查询，以及真实 JDBC 源数据生成、全量装载和模拟回放。使用型号不同的 4 vCPU CI 主机。Spark Driver 堆 1 GiB、local[2]、MySQL 768 MiB、MinIO 640 MiB。未清空操作系统或对象缓存，首次查询紧接入湖，重复查询复用 JVM。

| 订单量 | Seed（秒） | 全量装载（秒） | 回放（秒） | 首次查询（秒） | 原始测量 |
|---:|---:|---:|---:|---:|---|
| 10,000 | 0.620 | 12.104 | 3.491 | 0.193 | [10000](../evidence/capacity-10000.json) |
| 100,000 | 5.271 | 12.449 | 4.161 | 0.192 | [100000](../evidence/capacity-100000-rerun.json) |
| 1,000,000 | 32.183 | 17.578 | 5.106 | 0.178 | [1000000](../evidence/capacity-1000000-rerun.json) |

[完整容量矩阵与事件日志](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652421#artifacts)。
更早的独立执行：[100K](../evidence/capacity-100000.json) 和 [1M](../evidence/capacity-1000000.json)。基于三次观测的百分位数仅供描述性参考。

## 本地真实 AI 评测

[实际质量规则生成的 Gold 集](../evidence/ai-observed-gold.json) ·
[Qwen 仅 JSON 基线](../evidence/ai-real-v1.json) ·
[Qwen Schema 约束版本](../evidence/ai-real-v2.json)。
保留预测、Token 数量及耗时。模型语义质量仍不足。在 Linux AMD64 执行 `make ai-local` 可复现。
