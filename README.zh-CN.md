# Lakehouse Quality Lab · 湖仓质量保障实验平台

[项目文档导航](docs/index.md) · [数据流程](docs/data-flow.zh-CN.md) · [检查点与恢复](docs/checkpoint.zh-CN.md) · [测试手册](docs/testing.zh-CN.md)

[第二阶段工程审计、真实 CI 证据与架构图](docs/phase2.md)

第二阶段已完成独立 Doris、Kyuubi、管理 API、真实 Spark 集群故障、元数据治理和 Trigger CDC 验收，并执行 1 万、10 万、100 万订单容量校准。[实际证据索引](docs/evidence-index.md) · [API / SDK](docs/api.md) · [真实 AI 评测](docs/ai-evaluation.md)

[English](README.md) · [验证状态](docs/implementation-status.md) · [用例追踪](docs/test-strategy.md) · [版本矩阵](docs/compatibility-matrix.md)

平台用合成出行订单验证一个具体问题：源库写入、湖表提交、下游统计和断点重跑后，业务账能否对上。最小链路使用 MySQL、Spark、Iceberg JDBC Catalog 和 MinIO。Pytest 启动独立 Spark 进程，从 SQL 和对象存储两侧取证。[首次完整验收](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46607858667)

## 本地复现

准备 Python 3.12、uv、Java 21、GNU Make 和支持 `--wait` 的 Docker Compose，Windows 推荐使用 WSL2。Spark 以 local[2] 运行，常驻服务只有 MySQL 和 MinIO。首次运行要下载 PySpark、JAR 并构建 MinIO，需预留数 GiB 磁盘空间。

```sh
make doctor
make bootstrap
make up
make seed
make ingest
make smoke
make test
make integration
make report
make down
```

默认 1,000 单、种子 7。全量入湖后，DWD 对账期望为 1,000 单，支付金额为 3,685,241 分。运行 `make replay` 后，第 1 单经历更新、删除、重建，同时新增一单；预期为 1,001 单、支付金额 3,686,925 分。城市日和司机日汇总使用 UTC 业务日期，金额使用整数分。每个重试测试使用独立发布空间。

| 想验证什么 | 命令 | 看什么证据 |
|---|---|---|
| 没有 Docker 先跑规则 | `uv sync --frozen && make lint test` | 清洁对照和十二种脏数据的结构化断言 |
| 看真实快照和删除文件 | `make bootstrap iceberg` | `artifacts/history-*.json`、`delete-files-*.json` |
| 看四层质量对账 | 全量后执行 `make quality` | 每条规则的 SQL、差异数和最多五条样例 |
| 比较两种湖格式 | `make paimon` | 部分更新保留旧值，聚合表在同样的第二次写入时累加 |
| 验证 AI 评测器 | `make ai` | 固定 Mock 输出、F1、检索指标、工具调用与证据引用 |
| 执行工作负载组合 | `make suite MODE=extended` 或 `MODE=full` | 原始计时和全量模式的容器中断前后对账 |

切换规模前在新数据卷的 .env 里设置 LAB_SIZE 和 LAB_SEED。保留现有数据请使用 `make down`，`make reset` 会删除本项目数据卷。Allure 报告位于 `artifacts/allure-report/`。源码授权方式待仓库所有者决定。
