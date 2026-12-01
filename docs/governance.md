# Gravitino 元数据治理实验

依次执行 `make bootstrap`、`make up seed ingest`、`make governance`。可选 profile 固定 Gravitino 1.3.1，启用本地 Basic 认证与授权，MySQL Catalog 库挂载 JDBC 驱动。REST 绑定 127.0.0.1:18090。

```mermaid
flowchart TD
  U["两个认证用户"] --> G["Gravitino REST / RBAC"]
  G --> A["各自 metalake / JDBC Catalog"]
  A --> M["同一合成 MySQL 源库"]
  G --> X["跨 metalake 访问拒绝"]
```

实验创建两个独立 metalake 与认证用户，关联 jdbc-mysql Catalog，发现 lab.orders，创建临时源表并在 MySQL 演进 Schema，Gravitino 发现新列。自己的元数据读取成功；跨 metalake 返回 403，密码错误返回 401，reader 写操作返回 403。

两个 Catalog 使用同一合成 MySQL 数据库，证明元数据授权而非物理数据隔离。独立源身份与存储隔离仍规划。实验计量使用实测请求时间和假设费率，未知字节数与总成本为 null。

[测试实现](../tests/test_governance.py) · [原始证据](../evidence/metadata-governance.json) · [CI](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879687554) · [官方访问控制](https://gravitino.apache.org/docs/1.3.1/security/access-control)
