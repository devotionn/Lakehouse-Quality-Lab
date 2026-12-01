# 测试场景与风险追踪

每项连接需求、风险、输入、断言及证据。Pytest marker 和 Makefile 选择后端，文件版与 Compose 证据不能混用。

| ID / 风险 | 输入、测试步骤与预言机 | 测试入口 / 证据 |
|---|---|---|
| LAB-01 健康服务无数据 | 独立 Spark 读取，核对源 COUNT/SUM、Golden 城市汇总、真实 S3 对象大小 | [E2E](../tests/test_e2e.py)，business-smoke.json |
| DATA-01 种子漂移 | 手算前三笔 121、134、147 分；同种子 CSV/JSON Lines 字节一致 | [Dataset](../tests/test_dataset.py) |
| DQ-01 漏检 | 正常对照与十二种独立故障；全量差异计数及最多五样本 | [Quality](../tests/test_quality.py)，quality/{run}/{rule}.json |
| SYNC-01 重复或漏删 | 重复、迟到、删除、重建；状态提交后、Checkpoint 前失败并重放同窗口 | [E2E](../tests/test_e2e.py)，恢复与重放 JSON |
| ICE-01 快照分歧 | 插入 1/2、更新 1、删除 2；按 ID 读历史、回滚并核对行 | [test_history_and_rollback](../tests/test_iceberg.py)，history JSON |
| ICE-02 Schema / 分区演进错误 | 添加、重命名、重排、删除、INT 扩宽、拒绝 BOOLEAN；新旧数据和 spec ID，比较有无 bucket 谓词的文件数 | [Iceberg](../tests/test_iceberg.py) |
| ICE-03 压缩或过期丢数据 | 三次单行写入、重写、对账、过期旧历史后读活跃快照 | [Iceberg](../tests/test_iceberg.py)，compaction JSON |
| ICE-04 MOR 删除未生效 | 同文件十行删一行，断言剩余键与真实 position-delete 文件 content | [Iceberg](../tests/test_iceberg.py) |
| ICE-05 未提交数据可见 | Java API 暂存覆盖与并发 SQL 更新冲突；检查验证失败、当前及历史值；两个独立会话追加 | [Transactions](../tests/test_transactions.py)，冲突 JSON |
| ICE-06 对象已写但未发布 | 创建额外 Parquet、核对行数及快照；发现并清理老化文件孤儿；S3 仅清生成对象 | [Transactions](../tests/test_transactions.py)，orphan JSON |
| PAIMON-01 合并语义 | 50 版本、重复、迟到、删除重建；部分更新保留 b、聚合累加 a；并发追加、快照区间读 | [Paimon](../tests/test_paimon.py)，paimon-*.json |
| REL-01 重启隐藏丢单 | 停所属服务、确认不可访问、重启、核对源库与湖表业务键、金额、检查点、快照 | [chaos.py](../scripts/chaos.py)，[证据](../evidence/core-recovery.json) |
| PERF-01 尾延迟偏差 | 参数化 N、workers、rounds；保存原始每次计时、文件数、进程测量 | [Benchmark](../src/lakehouse_lab/benchmark.py)，benchmark-*.json |
| AI-01 虚构证据 | 固定 Provider；故意返回畸形输出与虚构引用 | [AI](../tests/test_ai.py)，ai-evaluation.json |
| GOV-02 跨引擎类型与可见性 | Doris 全字段、聚合、NULL、Decimal、DATE、epoch、刷新；Kyuubi JDBC 会话与真实引擎 | [Doris](../tests/test_doris.py)、[Kyuubi](../tests/test_kyuubi.py) |
| API-01 丢响应或重复执行 | 持久状态、幂等键冲突、角色、SDK 重试、真实 HTTP/CLI、超时 | [API](../tests/test_api.py)、[Live](../tests/test_api_live.py) |
| REL-02 Executor/Worker 故障 | 独立中断所属进程，断言 attempt、事件日志、Shuffle 结果与持久化对账 | [Distributed](../tests/test_distributed.py)，[FetchFailed](../evidence/distributed-shuffle-fetch.json) |
| SYNC-02 多表混合发布 | Checkpoint 前失败，旧清单不变，重试后对账旧/新固定快照 | [E2E](../tests/test_e2e.py) |
| CDC-01 事务回滚或重复投递 | 真实 Trigger DML、回滚、重复同步、状态对账 | [Live CDC](../tests/test_live_cdc.py)，[证据](../evidence/live-cdc.json) |
| GOV-03 跨租户元数据泄露 | Basic 认证、源发现、Schema 演进、reader 授权与跨 metalake 拒绝 | [Governance](../tests/test_governance.py) |
| AI-02 伪造输入报告 | 从真实规则失败构建 Gold，评分结构化根因标签，用量及价格存在时计量 | [Provider](../tests/test_ai_provider.py) |

<a id="sql-comparisons"></a>

## SQL 对账实现

可信 SELECT 每行返回一个差异，数据库全量计数，另一个有界查询最多返回五样例。在稳定发布上对账。Schema 错误是显式 ERROR；SQLite 暂存规则支持故意畸形数据，Spark 基线检查物理类型与仓库一致性。

Hash 对账使用共同明确字段/类型、排序列名、trim 后区分大小写的字符串、UTC 微秒、Decimal(38,4) 与 JSON 数组 null 标记。超出选定小数位会舍入；保留 Unicode 码点，如需规范化等价必须额外转换。Bucket 内按 SHA-256 与频次分组，保留重复多重性；摘要相等仅为概率性判断。按字段及分区深入排查；有界样例不能证明全量相等。

[质量代码](../src/lakehouse_lab/quality.py) · [需求](requirements.md) · [运行指南](testing.zh-CN.md) · [真实执行索引](evidence-index.md)
