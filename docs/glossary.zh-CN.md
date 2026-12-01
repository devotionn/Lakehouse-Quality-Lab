# 统一术语表

| 中文与标准英文 | 工程含义 |
|---|---|
| 快照（Snapshot） | 单表一次提交后的可读取版本。 |
| 检查点（Checkpoint） | 当前发布槽位已成功处理的最大 seq。 |
| 水位线（Watermark） | 本实验发布的源事件偏移边界，不等同于流处理事件时间水位线。 |
| 清单文件（Manifest File） | Iceberg 记录数据/删除文件的元数据文件；区别于本项目跨表发布清单。 |
| 元数据目录（Catalog） | 维护表标识与当前元数据指针。 |
| 数据倾斜（Data Skew） | 分区数据或计算负载不均。 |
| 幂等性（Idempotency） | 重复请求不改变最终业务状态。 |
| 乐观并发控制（Optimistic Concurrency Control） | 提交时检查并发冲突。 |
| 写时复制（Copy-on-Write，COW） | 修改时重写相关文件。 |
| 读时合并（Merge-on-Read，MOR） | 读取时合并变更与基础数据。 |
| 数据变更捕获（Change Data Capture，CDC） | 捕获源端插入、更新、删除。 |
| 数据质量（Data Quality，DQ） | 检查完整、准确、一致等不变量。 |
| 根因分析（Root Cause Analysis，RCA） | 基于证据确定故障根本原因。 |
| 质量门禁（Quality Gate） | 不满足验收条件即失败。 |
| 测试预言机（Test Oracle） | 独立确定预期结果的机制。 |
| 负向控制（Negative Control） | 故意注入异常，验证检测能力。 |
| 删除墓碑（Tombstone） | 保留删除版本，避免旧事件复活记录。 |
| ODS / DWD / DWS / ADS | 原始数据、明细、汇总、应用层。 |
| Shuffle / FetchFailed | 分布式数据交换 / 拉取中间结果失败。 |
| RBAC | 基于角色的访问控制。 |
