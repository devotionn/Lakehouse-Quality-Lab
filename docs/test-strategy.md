# 测试策略与场景追踪矩阵

下表逐项列出机制、失效模式、受控输入、预期结果（Oracle）与证据入口。Pytest Marker 与 Makefile 目标用于选择后端；本地文件后端和 Compose 执行的证据必须分别归属。

| 编号 | 原理与风险 | 测试设计、数据与断言 | 证据 |
|---|---|---|---|
| LAB-01 | 服务健康不代表存在数据 | 独立 Spark 读取，加上源库 COUNT/SUM、城市汇总预期与实际 S3 对象大小 | test_e2e.py、business-smoke.json |
| DATA-01 | 数据种子漂移导致对账失效 | 手算前三笔金额 121、134、147，重复导出逐字节一致的 CSV/JSON Lines | test_dataset.py |
| DQ-01 | 规则可能静默忽略坏数据 | 干净样本加十二种单一故障样本；统计全部差异并抽样五条 | test_quality.py、quality/{run}/{rule}.json |
| SYNC-01 | 确认丢失可能导致重复应用或丢失删除操作 | 投递重复、过期、删除和重建的键；状态提交后、检查点前停止，重复有界区间 | test_e2e.py、恢复与回放 JSON |
| ICE-01 | 提交祖先关系与读取结果可能分叉 | INSERT 1/2、UPDATE 1、DELETE 2；读取快照 ID，回滚并逐行精确对比 | test_history_and_rollback、history JSON |
| ICE-02 | 字段位置或分区规范变化可能破坏新旧文件混读 | 新增、重命名、调整顺序、删除字段；扩宽 INT、拒绝 BOOLEAN；读取新旧记录并检查 spec ID；分别统计使用和未使用 Bucket 谓词的计划文件数 | test_schema_partition_evolution、test_planned_files_follow_partition_filter |
| ICE-03 | 小文件重写或快照过期可能丢数据 | 三次单行写入、重写并对比记录，过期清理旧历史，重新读取当前快照 | test_compaction_and_expiration、compaction JSON |
| ICE-04 | MOR 可能使已删除记录仍然可见 | 单文件存储十行，删除一行；断言剩余键及实际 Position Delete 文件的内容编码 | test_mor_delete_files |
| ICE-05 | 暂存或竞争事务可能暴露未提交数据 | Java API 暂存覆盖写，并发 SQL 更新提交；断言校验失败及当前、历史值。两个独立会话追加不同记录 | test_transactions.py、conflict 与 concurrent JSON |
| ICE-06 | Catalog 发布前文件可能已持久化 | 暂存真实额外 Parquet 对象，读取数量和快照，发现并清理已超期的文件系统孤儿文件；S3 用例仅移除自身生成的测试对象 | test_unpublished_data_file、orphan JSON |
| PAIMON-01 | 主键语义取决于合并引擎 | 50 个版本、重复及迟到事件、删除与重建；部分更新保留 b，聚合求和累加 a；双并发追加写入端；重读快照区间 | test_paimon.py、paimon-*.json |
| REL-01 | 端点恢复可能掩盖数据丢失 | 停止受控依赖、观测访问失败、重启；核对 MySQL 与 Iceberg 去重键数、金额、检查点和快照 | scripts/chaos.py |
| PERF-01 | 预热与小样本使尾延迟失真 | 参数化 N、Worker 和轮数；保存每次耗时观测、文件数及进程测量 | benchmark-*.json |
| AI-01 | 看似优质的模型回答可能引用不存在的证据 | 评估固定提供方，再故意返回畸形响应及虚构引用 | test_ai.py、ai-evaluation.json |
| GOV-02 | 不同 SQL 引擎可能在类型或可见性上不一致 | Doris 对账完整订单字段、聚合、NULL、定点 Decimal、DATE、epoch 与刷新后 Schema；Kyuubi JDBC 验证真实 Spark 引擎及会话生命周期 | test_doris.py、test_kyuubi.py |
| API-01 | HTTP 响应丢失或重复提交可能导致重复执行 | 持久化状态、幂等键冲突、角色检查、SDK 重试、真实服务/CLI 执行及超时 | test_api.py、test_api_live.py |
| REL-02 | Executor 或 Worker 丢失可能破坏任务或中间结果 | 独立中断受控 Standalone Worker/Executor；断言尝试次数、事件日志、Shuffle 结果及已持久化的 Iceberg 合计 | test_distributed.py |
| SYNC-02 | 消费者可能观察到未完成的多表发布 | 检查点前失败、保留旧 Manifest、重试并对比固定的旧/新版本 | test_e2e.py |
| CDC-01 | 实际源事务可能回滚或重复投递 | 执行源 DML、回滚、重复同步与状态对账 | test_live_cdc.py |
| GOV-03 | 元数据发现可能暴露其他租户信息 | Gravitino Basic 认证、真实源发现、修改 Schema、授予读取角色并验证拒绝跨 Metalake 访问 | test_governance.py |
| AI-02 | 评测可能使用虚构的输入报告 | 从实际执行的规则失败构建 Gold 集，评分结构化根因标签；在提供 Token 和价格时计量成本 | test_ai_provider.py |

## SQL 对账方法

校验器执行可信的 SELECT 语句，每条差异返回一行。数据库统计差异总数，单独的有界查询最多返回五条样例。应在稳定的发布版本上执行对账。Schema 错误明确标记为 ERROR。SQLite 暂存规则包接受故意构造的畸形输入；Spark 基线规则包检查物理 Schema 类型并执行数仓对账。

哈希对账时，两份输入共享明确的字段与类型 Schema、排序后的列名、去除首尾空白且区分大小写的字符串、UTC 微秒时间戳、Decimal(38,4) 以及 JSON 数组中的 null 标记。超过指定小数精度的值会被舍入。保留 Unicode 码点；当需要不同 Unicode 归一化形式等价时，应指定额外转换。分桶归集 SHA-256 摘要及出现频次，保留重复记录的数量。摘要相等是概率性结论，应以字段级和分区级对账进一步定位。有界样例仅展示失败线索，不能证明全量完全相等。
