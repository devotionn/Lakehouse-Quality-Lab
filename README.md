# Lakehouse Quality Lab｜湖仓质量保障实验室

**简体中文** | [English](README.en.md)

[完整文档导航](docs/index.md) · [架构](docs/architecture.md) · [验收证据](docs/evidence-index.md) · [术语表](docs/glossary.zh-CN.md)

## 项目简介与适用人群

这是以合成出行订单为业务载体、可实际执行的数据质量与湖仓测试开发实验室。重点不是让容器启动，而是验证订单从源库、湖表、数仓指标到故障恢复后的业务账是否一致。适合大数据测试开发、数据工程、质量平台工程师及面试实践者。它不是生产级数据平台，也不包含真实企业数据。

## 实际架构

```mermaid
flowchart TD
  M["MySQL 合成订单与事件"] --> S["Spark JDBC / SQL"]
  S --> I["Iceberg ODS → DWD → DWS → ADS"]
  I --> O["MinIO 数据与元数据文件"]
  I --> C["MySQL JDBC Catalog"]
  I --> P["发布清单与 Checkpoint"]
  O --> R["独立 Spark 读回"]
  C --> R
  R --> Q["Pytest 与 SQL 对账"]
```

读写路径、发布边界、可选引擎见[架构说明](docs/architecture.md)。独立读进程核对源表、确定性预言机与实际对象；默认最小链路不是分布式生产部署。

## 技术组件与版本

| 组件 | 版本 |
|---|---|
| Spark / Iceberg | 4.0.1 / 1.10.1 |
| MySQL / Connector/J | 8.4.6 / 9.4.0 |
| MinIO | RELEASE.2025-09-07T16-13-09Z |
| Paimon | 1.4.2 |
| Doris / Kyuubi / Gravitino | 4.1.5 / 1.12.0 / 1.3.1 |
| Python / Java | CI 基线 3.12 / 21 |

完整版本、架构与兼容性边界见[版本矩阵](docs/compatibility-matrix.md)。

## 真实验收与功能矩阵

已验收代码：`6fc544d4259a53c69ac818c88e187471b51f13e2`，62 个不重复的选定 Pytest 用例通过。以下为历史验收，不代表本次文档提交已运行测试。

| 能力 | 历史验收 |
|---|---|
| 核心入湖、Iceberg、对账、恢复、Paimon | [通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768371) |
| Doris、Kyuubi、API、Spark Standalone、治理、Trigger CDC | [六项服务任务通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768752) |
| 1 万、10 万、100 万订单 | [通过](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46717768738) |
| 真实 AI 模型 | 执行已验证，语义质量未通过 |

[原始 JSON 与 JUnit](docs/evidence-index.md) · [已知限制与实现状态](docs/implementation-status.md)

## 业务与数据流转

默认种子 7、1,000 单。源表经 JDBC 进入 ODS，DWD 保留有效订单、关联行程，DWS 汇总城市日和司机日，ADS 汇总城市日运营指标。业务金额使用整数分，日期按 UTC。全量 1,000 单、3,685,241 分；重放至 seq 6 后 1,001 单、3,686,925 分。迟到行程允许城市为空。

[字段与业务粒度](docs/data-flow.zh-CN.md) · [Checkpoint 与幂等](docs/checkpoint.zh-CN.md)

## 快速启动与完整运行

Linux / macOS；Windows 使用 WSL2。准备 Python 3.12、Java 21、uv、GNU Make、Docker Compose v2（支持 --wait）。首次需要下载 JVM 依赖并构建 MinIO，预留数 GiB 磁盘。Java 17 与 Python 3.11 的支持边界见版本矩阵。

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

本地 Allure 报告：`artifacts/allure-report/index.html`，建议通过本地 HTTP 服务打开。启动生成随机本地凭据，复用数据卷时保留同一 .env。

| 操作 | 命令 |
|---|---|
| 快速规则回归 | `uv sync --frozen && make lint test` |
| 文件版 Iceberg | `make bootstrap iceberg` |
| 质量对账 / 重放 | `make quality` / `make replay` |
| 湖表元数据 | `PYTHONPATH=src uv run --env-file .env python -m lakehouse_lab.cli inspect` |
| 生成异常数据 | `PYTHONPATH=src uv run python -m lakehouse_lab.cli export --size 10000 --seed 7 --fault amount` |
| 完整核心与故障实验 | `make suite MODE=full` |
| 停机保留数据 | `make down` |
| 删除本项目数据卷 | `make reset`（破坏性操作） |

## 测试、故障注入及性能

[测试手册](docs/testing.zh-CN.md) · [测试风险追踪矩阵](docs/test-strategy.md) · [质量门禁](docs/quality-gates.md)

核心服务故障：完成入湖后运行 `make chaos`。可选 Doris、Kyuubi、API、分布式 Spark、CDC、治理实验的命令和前置条件见[第二阶段工程审计](docs/phase2.md)。性能实验使用 `make benchmark ROUNDS=3 WORKERS=2`，规模实验在独立数据卷配置 LAB_SIZE（1K/10K/100K/1M 对应数值）与 LAB_SEED 后运行 `make capacity LAB_SIZE=10000` 等。历史结果不等于生产吞吐量。

## AI Evaluation

`make ai` 验证固定输出与负向控制；`make ai-local` 在 Linux AMD64 实际运行固定版本模型并比较结构化输出。真实模型仍会虚构引用，语义门禁未通过。[详细指标](docs/ai-evaluation.md)。

## 文档导航与路线图

[按学习与工程路径阅读](docs/index.md) · [技术选型](docs/technology-selection.md) · [开发贡献](CONTRIBUTING.md) · [中文文档规范](docs/documentation-standards.zh-CN.md) · [安全边界](SECURITY.md) · [路线图](ROADMAP.md)

尚未实现的能力包括通用 binlog/GTID CDC、按发布清单安全回收历史快照、物理租户隔离、跨主机网络与磁盘故障实验。源码授权方式待仓库所有者决定。
