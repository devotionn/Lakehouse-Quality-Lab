# 全仓库语言审计清单

基线：`9af5020454dc0c80ac9f50a0cda13a7d87f19c79`。本清单覆盖该 Git Tree 的 125 个文件。已修改指本次分支中的内容变更；并不表示通过全部 CI。原始证据、机器配置和契约保留。对未发现普通英文说明的源码，只记录扫描结果，不宣称完成逐函数深度走读。

| 路径 | 基线内容 | 目标 / 处理 | 风险 | 状态 |
|---|---|---|---|---|
| `.env.example` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `.github/workflows/capacity.yml` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `.github/workflows/jvm-cache.yml` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `.github/workflows/phase2.yml` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `.github/workflows/quality.yml` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `.gitignore` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `AGENTS.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `CHANGELOG.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `CONTRIBUTING.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `LICENSE` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `Makefile` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `README.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `README.zh-CN.md` | 中文 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `ROADMAP.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `SECURITY.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `config/ai-golden-v1.json` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `config/fixture-rules.yml` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `config/jars.json` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `config/kyuubi-jars.json` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `config/lakehouse-rules.yml` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `config/paimon-jars.json` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `docker-compose.yml` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `docs/adr/0001-local-first.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `docs/ai-evaluation.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `docs/api.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `docs/architecture.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `docs/checkpoint.zh-CN.md` | 中文 | 已有中文，保留 | 链接与事实 | 保留 |
| `docs/compatibility-matrix.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `docs/data-flow.zh-CN.md` | 中文 | 已有中文，保留 | 链接与事实 | 保留 |
| `docs/evidence-index.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `docs/governance.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `docs/implementation-status.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `docs/index.md` | 中文 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `docs/phase2.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `docs/quality-gates.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `docs/requirements.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `docs/technology-selection.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `docs/test-strategy.md` | 英文为主 | 中文/兼容入口 | 链接与事实 | 已提交，待回归 |
| `docs/testing.zh-CN.md` | 中文 | 已有中文，保留 | 链接与事实 | 保留 |
| `evidence/ai-observed-gold.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/ai-real-v1.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/ai-real-v2.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/api-live.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/api-real-ingest-replay.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/capacity-10000.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/capacity-100000-rerun.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/capacity-100000.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/capacity-1000000-rerun.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/capacity-1000000.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/capacity-final-10000.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/capacity-final-100000.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/capacity-final-1000000.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/core-recovery.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/distributed-executor.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/distributed-shuffle-fetch.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/distributed-shuffle.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/distributed-worker.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/doris-orders.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/doris-timeout.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/doris-types.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/junit/fast-results.xml` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/junit/persistence-results-amd64.xml` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/junit/persistence-results-arm64.xml` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/junit/phase2-api-test.xml` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/junit/phase2-distributed.xml` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/junit/phase2-doris.xml` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/junit/phase2-governance.xml` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/junit/phase2-kyuubi.xml` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/junit/phase2-live-cdc.xml` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/kyuubi-jdbc.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/kyuubi-lifecycle.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/live-cdc.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/metadata-governance.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `evidence/phase2-final-acceptance.json` | 原始记录 | 原样保留 | 高，禁止改写 | 待本分支 CI 校验 |
| `infra/GatewayContract.java` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `infra/gravitino-start.sh` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `infra/kyuubi-start.sh` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `infra/kyuubi.Dockerfile` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `infra/minio.Dockerfile` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `pyproject.toml` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `scripts/bootstrap.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `scripts/chaos.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `scripts/diagnostics.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `scripts/distributed_workload.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `scripts/doctor.py` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `scripts/jars.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `scripts/local-ai.sh` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `scripts/report.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/__init__.py` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `src/lakehouse_lab/ai_eval.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/ai_provider.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/api.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/benchmark.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/capacity.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/cli.py` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `src/lakehouse_lab/dataset.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/iceberg.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/live_cdc.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/paimon.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/pipeline.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/publication.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/quality.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/runtime.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/sdk.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `src/lakehouse_lab/usage.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `tests/conftest.py` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `tests/test_ai.py` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `tests/test_ai_provider.py` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `tests/test_api.py` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `tests/test_api_live.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `tests/test_boundaries.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `tests/test_dataset.py` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `tests/test_distributed.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `tests/test_doris.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `tests/test_e2e.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `tests/test_governance.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `tests/test_iceberg.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `tests/test_kyuubi.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `tests/test_live_cdc.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `tests/test_paimon.py` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `tests/test_publication.py` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `tests/test_quality.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `tests/test_transactions.py` | 代码/机器数据 | 普通说明中文；契约不变 | 机器契约 | 已提交，待回归 |
| `tests/test_usage.py` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |
| `uv.lock` | 代码/机器数据 | 保留机器内容/未发现需改说明 | 机器契约 | 未修改 |

新增：README.en.md、docs/glossary.zh-CN.md、docs/documentation-standards.zh-CN.md、docs/engineering-diagrams.zh-CN.md、本清单及文档检查工具。英文 README、技术术语、代码、错误文本与原始日志保留英文。深度函数级 Docstring、逐用例详细说明和完整 Mermaid 渲染需以实际审查及 CI 为准。
