# 一笔订单如何进入经营指标

默认样本为 1,000 单，种子为 7。先执行 `make seed ingest smoke`。seed 建立源表和固定事件序列，ingest 负责全量发布，smoke 用另一个 Spark 进程读回并对账。

| 层 | 输入 → 输出 | 数据粒度与核对方法 |
|---|---|---|
| 源 → ODS | cities、users、drivers、vehicles、trips、orders、payments、gps_events、cdc_events → lab.ods 同名表 | Spark 经 JDBC 读取；订单对源库核行数和金额，支付单独保留供交叉验证 |
| ODS → DWD | orders → order_state → dwd.orders | 每个订单保留最高业务版本；墓碑排除已删除订单；左连接 trips，迟到维度保留空值 |
| DWD → DWS | dwd.orders → dws.city_day、dws.driver_day | 分别按城市或司机及业务日聚合订单数和实付金额；检查空维度分组是否丢失 |
| DWS → ADS | dws.city_day → ads.operations | 汇总各城市日的订单数和实付金额；司机日报用于独立核对，不再与城市日报相加 |

## 可手算的验收样例

第 1 单的初始金额为 121 分。默认全量的实付总额为 3,685,241 分。回放至偏移 4 时，第 1 单删除，剩余 999 单。偏移 5 将其以 904 分重建，偏移 6 新增 901 分订单。最终应有 1,001 单，实付合计 3,686,925 分。新单尚无 trip 时，城市为空也是有效结果。

在使用 lab Catalog 的 Spark SQL 会话中运行：

```sql
SELECT count(*) AS orders, sum(paid_cents) AS paid FROM lab.dwd.orders;
SELECT sum(orders), sum(paid_cents) FROM lab.dws.city_day;
SELECT sum(orders), sum(paid_cents) FROM lab.dws.driver_day;
SELECT orders, paid_cents FROM lab.ads.operations;
```

四次读取应选择同一个已完成发布的时点。全量后的 `make quality` 使用原始订单和支付作为基线，回放后的校验则使用变更后的预期值。对于有多表一致性要求的消费者，应使用 Manifest 中固定的各表快照，而非直接读取各表最新快照。[实现](../src/lakehouse_lab/pipeline.py) · [重放与恢复](checkpoint.zh-CN.md) · [架构设计](architecture.md)

## 第二阶段数据流

```mermaid
flowchart TD
  A["固定 Mock 事件"] --> C["ODS cdc_events"]
  B["MySQL 实际 DML / trigger"] --> E["ODS live_cdc_events"]
  C --> D["槽位 1 状态表"]
  E --> F["槽位 2 状态表"]
  D --> G["DWD → DWS → ADS"]
  F --> H["槽位 2 DWD → DWS → ADS"]
  G --> M["Checkpoint + Manifest"]
  H --> M
  M --> R["按快照读取"]
```

两个数据源共享确定性基线和原始维度表。真实 CDC 使用独立 live_orders，避免改动默认源订单集。运行 `make live-cdc` 验证事务回滚、真实变更、失败重跑和新发布版本；运行 `make capacity LAB_SIZE=10000` 在新数据卷中测量实际全量入湖和重放。见 [阶段二验收](phase2.md)。
