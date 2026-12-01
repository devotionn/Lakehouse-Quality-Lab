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

四次读取应选择同一个已完成发布的时点。全量后的 `make quality` 使用原始订单和支付作为基线，回放后的校验则使用变更后的预期值。[实现](../src/lakehouse_lab/pipeline.py) · [重放与恢复](checkpoint.zh-CN.md)
