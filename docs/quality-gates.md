# 质量门禁（Quality Gate）

| 触发 | 检查 | 失败证据 |
|---|---|---|
| Pull Request | Ruff lint/format、mypy、选定 Pytest、覆盖率、依赖审计、高危 Bandit | JUnit XML、覆盖率、Allure 原始结果、审计 |
| 推送工程分支或 main | 快速门禁及真实 Docker 持久化 | 独立 Spark smoke、MySQL/MinIO、元数据与恢复、失败服务日志 |
| 每周 / 手动 | 选择模式、运行架构；full 含查询计时和隔离依赖中断 | 原始测量、资源限制、检查点、快照与 Allure HTML |
| Phase 2 推送 / 手动 | 独立播种的真实 Doris、Kyuubi、Uvicorn、Standalone、Gravitino、Trigger CDC | JUnit/Allure/JSON 与分布式事件日志 |
| 容量校准 | 10K/100K/1M 各用新数据卷 | Golden、耗时、资源限制、原始事件日志 |

复用 JVM 准备工作流填充按内容寻址的 JAR、Allure CLI 缓存。恢复后独立校验固定 SHA-256；Maven Central 限流及临时下载失败通过有界退避重试官方地址，最终下载失败仍为 CI 失败。

规则执行错误为错误级门禁失败；脏数据意外通过也失败；无操作重跑以业务状态对账验证。跳过和未选用例不扩大覆盖率。依赖审计及 Bandit 不替代镜像或 JVM 安全审查。快速组覆盖率不代表其他任务。GitHub 强制分支保护由所有者设置。

[现有工作流](../.github/workflows/quality.yml) · [历史证据](evidence-index.md)
