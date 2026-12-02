# 测试执行与证据阅读

| 要回答的问题 | 前置条件及命令 | 通过依据 |
|---|---|---|
| 坏数据是否真能被检出 | uv sync --frozen，然后 make test | 正常对照通过；十二种独立故障命中指定规则；每条规则最多返回五个差异样例 |
| 容器里的业务数据是否落盘 | 先执行 `make bootstrap`，另起一次调用执行 `make up`，然后 `make integration` | 独立 Spark 进程核对源库、预期数据（Golden）、ADS，还检查 MinIO 中被引用文件的大小 |
| 老数据能否被新 Schema 读到 | make bootstrap iceberg | 新旧文件混读、快照回滚、分区裁剪、删除文件与冲突提交均有数据断言 |
| 不同主键合并策略有何区别 | make bootstrap paimon | 同一组写入在 partial-update 中保留未改字段，在 aggregation 中对数值求和 |
| 服务恢复会不会丢单 | 完成入湖后 make chaos | 确认端点确实中断；恢复后核对业务键、金额、checkpoint 和 snapshot |
| 性能数字来自哪里 | 完成入湖后 make benchmark ROUNDS=3 WORKERS=2 | 查看原始耗时、并发、文件数、进程资源采样及硬件；三轮的 P99 接近最大观测值 |
| AI 评测能否发现退化 | make test ai | 测试故意提交错误标签、虚构引用和畸形输出；固定 Mock 无需密钥 |
| 跨引擎 | make doris / make kyuubi | 实际外部 Catalog / JDBC Spark 会话、字段和聚合、超时等 |
| 管理接口 | 在全新数据卷先执行 `make up seed`，不要提前 ingest，再执行 `make api-test` | Uvicorn TCP、SDK、真实 Spark CLI 首次入湖、增量回放、超时和重跑 |
| 分布式可靠性 | make distributed | 两个独立 Worker、Executor 和 Worker 故障、Shuffle 重算及实际 Spark event log |
| 治理 | make governance | Gravitino 元数据、Schema 变化、角色和跨 metalake 权限 |
| 真变更与发布 | make live-cdc | MySQL 事务触发器、旧快照一致性、检查点及对账 |
| 规模校准 | make capacity LAB_SIZE=10000 | 真实 JDBC 入湖、重放、原始测量与 event log |

## 怎样定位一次失败

从 JUnit 或 Allure 找到用例与参数。SQL 规则失败时，打开 artifacts/quality 下对应 run 的规则 JSON，先看 status、SQL 和 mismatch_count，再读 sampled_mismatches。ERROR 表示执行出错，FAIL 表示查询执行成功且查到了差异。样例展示定位线索，全量差异数由数据库计算。

若是数据恢复问题，按 run_id 连接各次 replay，再比较源库和 DWD。若是存储语义问题，读取 history、conflict、orphan 或 delete-files JSON，沿快照、Manifest 和实际文件定位。CI 失败时下载对应架构的 Artifact；本地执行 `make report` 生成 HTML。用例到风险的逐项映射见 [测试策略](test-strategy.md)，历史执行结果及原始证据参见 [证据索引](evidence-index.md)。

## 如何增加一个用例

先写出会失败的不变量，再构造一个正常和一个异常样本。SQLite 原始暂存规则放在 config/fixture-rules.yml，实际湖表对账放在 config/lakehouse-rules.yml。新增 SQL 返回每条差异的业务键和必要字段，由引擎包装计数和抽样。变更后先运行目标文件，再运行对应后端的测试组。基准结果和 Mock 分数均需保留其运行条件。
