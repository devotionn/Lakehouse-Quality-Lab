# CI/CD 质量门禁

| 触发条件 | 检查项 | 失败证据 |
|---|---|---|
| Pull Request | Ruff 代码检查与格式、mypy、所选 Pytest 单元和回归测试、覆盖率、依赖审计及 Bandit 高危扫描 | JUnit XML、覆盖率输出、Allure 原始结果和审计发现 |
| 推送 build 分支或 main | 同样的快速门禁，加上真实 Docker 持久化 | 独立 Spark 冒烟、MySQL/MinIO、元数据、恢复及失败时的服务日志 |
| 每周 / 手动 | 选择工作负载和 Runner 架构；full 包含查询计时及隔离依赖中断 | 原始观测、资源限制、检查点与快照证据、生成的 Allure HTML |
| 第二阶段推送 / 手动 | 各自独立 seed 的真实 Doris、Kyuubi、Uvicorn、Spark Standalone、Gravitino 与真实 Trigger CDC 作业 | 各模块 JUnit/Allure/JSON，分布式 Spark 事件日志 |
| 容量校准 | 10K、100K、1M 各自独立的全新数据卷 | 预期记录、耗时、资源限制和原始 Spark 事件日志 |

可复用 JVM 准备工作流在并行持久化作业之前，为固定版本 JAR 与 Allure CLI 归档填充按内容索引的缓存。每份恢复的产物独立校验固定 SHA-256。Maven Central 临时限流或获取失败时，在官方 Central 端点使用有限退避重试；下载最终失败仍作为 CI 失败。

错误级别的规则执行错误即为门禁失败。脏数据对照意外通过时测试失败。无变化重跑通过业务状态对账验证。跳过或 Marker 未选中的测试不计为新增覆盖。依赖审计检查 Python 包已发布的安全公告；Bandit 检查高危发现，两者均不能替代镜像或 JVM 依赖安全审查。覆盖率仅对应所选执行，快速套件覆盖率不包含其他作业执行内容。将 GitHub 检查设为分支保护的必需项属于仓库所有者的设置。
