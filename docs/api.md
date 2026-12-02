# 管理 API 与 Python SDK

依次运行 `make bootstrap`、`make up`、`make seed`，然后执行 `make api`。Uvicorn 监听 127.0.0.1:18080。Bootstrap 生成独立的管理员和只读用户 Token。每个 `artifacts/api` 目录仅允许一个 Supervisor（作业管理器），文件锁阻止并行 Supervisor。OpenAPI 文档位于 `/docs`。

| 方法 | 路径 | 身份 |
|---|---|---|
| POST | /jobs | admin |
| GET | /jobs/{id} | admin 或 reader |
| POST | /jobs/{id}/rerun | admin |
| GET | /rules | admin 或 reader |
| GET | /jobs/{id}/reports | admin 或 reader |
| GET | /jobs/{id}/report?name=... | admin 或 reader |

作业仅限 ingest、replay（high）、quality 和 snapshot（table）。写请求必须传入 Idempotency-Key；相同请求和键返回既有作业，相同键但请求体或父作业变化时返回 HTTP 409。终态作业可使用新键与 parent_id 重新运行。

作业状态（保留 API 实际字段值）：queued（排队）、running（运行）、succeeded（成功）、failed（失败）、timed_out（超时）、interrupted（中断）。

```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> running
  queued --> interrupted
  running --> succeeded
  running --> failed
  running --> timed_out
  running --> interrupted
```

作业以串行方式在进程组内运行现有 CLI，超时时向所管理的进程组发送信号。SQLite 持久化状态，重启后未完成作业标记为 interrupted。报告接口仅暴露已生成的 JSON。SDK 对临时传输错误及 HTTP 502/503/504 使用相同幂等键重试。

```python
import os
from lakehouse_lab.sdk import LabClient
with LabClient("http://127.0.0.1:18080", os.environ["LAB_API_ADMIN_TOKEN"]) as client:
    job = client.submit("snapshot", table="lab.ods.orders", key="inspect-initial")
    result = client.wait(job["id"], timeout=60)
    if result["state"] == "succeeded":
        print(client.report(job["id"], "metadata-inspector.json"))
```

使用 `PYTHONPATH=src uv run --env-file .env python` 执行示例。`make api-test` 需要全新且已 seed 的数据卷（任何 ingest 前先执行 `make up seed`），验证真实 TCP/Uvicorn、SDK、实际首次入湖、增量回放和快照。分布式调度、TLS 终止和生产级多租户授权仍为计划项。
