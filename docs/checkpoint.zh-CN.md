# 检查点、幂等与恢复

MySQL 的 checkpoint 表按发布槽位记录已完成的最大 seq。默认业务槽位为 1，恢复测试为每个用例分配独立槽位。seq 表示投递位置，version 表示订单业务版本，Iceberg snapshot_id 标识某张表的一次提交。这三个值承担不同职责。

1. 发布者持有 MySQL 命名锁，读取 low。调用方给出的 high 不能超过源事件最大 seq。
2. 从 MySQL 读取 (low, high]，按 seq 合并到 ODS。每个订单按 version、seq 倒序选一条，只有更高版本才更新状态。删除也保留版本。
3. 重建明细和汇总，成功后在 MySQL 事务中更新检查点。相同 high 再次调用时，记录 already_applied。
4. 每次尝试写出 replay JSON。run_id 关联一次调用中的尝试，batch_id 标识槽位和上下界。内建有限重试针对 ConnectionError，其他异常记录并抛出。

| 故障位置 | 可见状态 | 恢复验证 |
|---|---|---|
| 状态表已提交、客户端未收到确认 | 状态表可能已前进，检查点仍是 low | 用相同 high 重放，过期版本不覆盖新值，删除不复活 |
| 下游表已写完、检查点未提交 | 明细与指标可能已更新 | 再次发布后核对订单数、金额和检查点 |
| MySQL 服务重启 | 旧 JDBC 池可能保留失效连接 | 重建 Spark 会话和 Catalog 连接，比较源库和湖表的键数、金额、快照 |
| 对象写完、尚未发布元数据 | 对象存在，读者仍看到旧快照 | 检查可见行数、快照 ID、文件引用，再清理测试创建的孤儿对象 |

排障先在 MySQL 查询 `SELECT id,seq FROM checkpoint` 和 `SELECT MAX(seq) FROM cdc_events`，再比对同一批的 replay 记录。不要手动提高检查点来跳过失败批次。各湖表独立提交，中途读取可能看到不同阶段；当前模拟 outbox 也没有提供 binlog 捕获。[恢复用例](../tests/test_e2e.py) · [事务用例](../tests/test_transactions.py)
