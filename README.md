# Lakehouse Quality Lab · 湖仓质量保障实验平台

一个可运行、可复现、可取证的湖仓数据质量与大数据测试开发实验平台。以合成出行订单为例，验证从源库写入、湖表提交到下游统计和断点恢复的完整链路，确保业务数据不丢、不重、金额一致。

[项目文档导航](docs/index.md) · [项目架构](docs/architecture.md) · [一笔订单的数据流程](docs/data-flow.zh-CN.md) · [检查点与恢复](docs/checkpoint.zh-CN.md) · [测试手册](docs/testing.zh-CN.md)

[第二阶段工程审计与架构图](docs/phase2.md) · [实际执行证据](docs/evidence-index.md) · [实现状态](docs/implementation-status.md) · [测试场景追踪](docs/test-strategy.md) · [版本矩阵](docs/compatibility-matrix.md)

## 项目如何工作

```mermaid
flowchart TD
  A["合成出行订单"] --> B["MySQL 源库"]
  B --> C["Spark JDBC 入湖"]
  C --> D["Iceberg v2 · MinIO"]
  D --> E["ODS / DWD / DWS / ADS"]
  E --> F["独立 Spark SQL 读取"]
  A --> G["确定性预期数据"]
  G --> H["Pytest 质量对账"]
  F --> H
```

最小链路使用 MySQL、Spark、Iceberg v2 JDBC Catalog 和 MinIO。独立 Spark 进程查询湖表，与不依赖 Spark SQL 的确定性预期数据（Oracle）对账，并检查 Catalog 所引用的实际对象。默认工作负载包含 1,000 笔订单。[首次容器完整验收及可下载证据](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46607858667)。

第二阶段还验证了 Doris 外部查询、Kyuubi JDBC 网关、管理 [API / SDK](docs/api.md)、双 Worker Spark 集群恢复、[元数据治理](docs/governance.md)、事务触发器 CDC 以及 1 万、10 万、100 万订单容量校准。[真实 AI 评测](docs/ai-evaluation.md)已执行，但模型语义质量未达到门禁要求。

## 快速启动

使用 Linux 或 macOS，准备 Python 3.11/3.12、uv、GNU Make、Java 17/21，以及支持 `--wait` 的 Docker Compose v2。实际验收基线为 Python 3.12 和 Java 21。Windows 用户建议在启用了 Docker Desktop 集成的 WSL2 文件系统中运行。Spark 以宿主机 local[2] 模式运行，MySQL 和 MinIO 常驻容器。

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

首次引导会下载 PySpark、经 SHA-256 校验的版本固定 JVM 依赖，并从固定源码归档构建 MinIO 镜像。请预留数 GiB 的下载和构建缓存空间。服务仅监听本地回环地址。Bootstrap 随机生成本地凭据；复用数据卷时需保留原有 `.env`。

通过本地 HTTP 服务打开 `artifacts/allure-report/index.html` 查看 Allure 报告。

## 运行后如何判断数据正确

默认 1,000 单、种子 7。全量入湖后，DWD 预期有 1,000 单，实付金额为 3,685,241 分。运行 `make replay` 后，第 1 单经历更新、删除、重建，同时新增一单；最终预期为 1,001 单、实付金额为 3,686,925 分。城市日和司机日汇总使用 UTC 业务日期，金额使用整数分。每个恢复测试使用独立发布空间。

| 想验证什么 | 命令 | 通过依据或效果 |
|---|---|---|
| 无 Docker 快速开发 | `uv sync --frozen && make lint test` | 不依赖凭据，验证确定性规则和十二种异常对照 |
| 查看真实 Iceberg 文件 | `make bootstrap iceberg` | 本地磁盘写入和读取；快照、Manifest 和删除文件证据（`artifacts/history-*.json`、`delete-files-*.json`） |
| 验证全量质量规则 | 全量后执行 `make quality` | ODS、DWD、DWS 对账；每条规则的 SQL、差异数和最多五条样例 |
| 增量回放及幂等 | `make replay` | 将合成 MySQL Outbox 事件发布至序号 6；重复回放保持逻辑状态 |
| 检查元数据 | `PYTHONPATH=src uv run --env-file .env python -m lakehouse_lab.cli inspect` | 记录实际元数据、快照、Manifest 和文件样例 |
| 导出数据 | `PYTHONPATH=src uv run python -m lakehouse_lab.cli export --size 10000 --seed 7 --fault amount` | 导出 CSV、JSON Lines 及干净的预期数据 |
| 比较两种湖格式 | `make paimon` | 部分更新保留未改字段，聚合表再次写入时累加 |
| 验证 AI 评测器 | `make ai` | 固定 Mock 输出、F1、检索指标、工具选择和证据引用 |
| 最小、扩展、全量套件 | 启动后执行 `make suite MODE=minimal`、`extended` 或 `full` | 扩展模式增加 Paimon、离线 AI 评测和基准；全量模式还验证两个受控 Compose 依赖的中断与恢复 |
| 切换数据规模 | 首次 seed 前在 `.env` 设置 `LAB_SIZE` 和 `LAB_SEED` | 支持 1K、10K、100K、1M；已有数据卷拒绝混入不同样本规模 |
| 停止或清理 | `make down` 或 `make reset` | 前者保留数据；后者会删除本项目 Compose 数据卷 |

## 验收证据与使用边界

原始证据位于 `artifacts/`，GitHub Actions 提供可下载的执行产物。[最终验收](docs/evidence-index.md)记录了代码版本、CI、JUnit、Allure、JSON、Spark Event Log 和容量实测结果。

使用通过结果前请阅读[已知限制](docs/implementation-status.md)。Trigger CDC 不等同于通用 Binlog CDC，Snapshot Manifest 不等同于 Iceberg 跨表 ACID，单机容器多 Worker 不代表生产级跨主机集群，合成百万订单不代表生产吞吐能力。

源码授权方式仍待仓库所有者决定，第三方组件保留各自许可证。
