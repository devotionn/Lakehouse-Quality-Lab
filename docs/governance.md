# Gravitino 元数据治理实验

依次执行 `make bootstrap`、`make up seed ingest`，然后执行 `make governance`。此可选配置固定 Gravitino 1.3.1，启用本地 Basic 认证及授权，并将 JDBC 驱动挂载到 MySQL Catalog 库目录。REST 服务监听 127.0.0.1:18090。

验收创建两个独立 Metalake 和认证用户，关联 jdbc-mysql Catalog，发现 lab.orders；在 MySQL 中创建临时源表并修改 Schema。Gravitino 可发现新增列。本租户的元数据发现成功，跨 Metalake 读取返回 403，无效密码返回 401，只读用户修改操作返回 403。

两个 Catalog 均访问同一合成 MySQL 数据库。实验仅证明元数据授权；物理存储隔离及独立源端身份仍为计划项。实验性用量计量使用观测请求耗时和假设费率，未知的字节数和总成本保持 null。

[实际证据](../evidence/metadata-governance.json) ·
[CI](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46713652527/job/142879687554) ·
[官方访问控制文档](https://gravitino.apache.org/docs/1.3.1/security/access-control)
