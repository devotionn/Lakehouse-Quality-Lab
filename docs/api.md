# 管理 API 与 SDK

依次运行 `make bootstrap`、`make up`、`make seed`、`make api`。Uvicorn 监听 127.0.0.1:18080。Bootstrap 生成独立 admin/reader Token。每个 artifacts/api 目录仅允许一个监督者，文件锁阻止并行监督者。OpenAPI 位于 /docs。

| 方法 | 路径 | 身份 |
|---|---|---|
| POST | /jobs | admin |
| GET | /jobs/{id} | admin 或 reader |
| POST | /jobs/{id}/rerun | admin |
| GET | /rules | admin 或 reader |
| GET | /jobs/{id}/reports | admin 或 reader |
| GET | /jobs/{id}/report?name=... | admin 或 reader |

任务限定 ingest、replay（high）、quality、snapshot（table）。写操作需要 Idempotency-Key；同请求及键返回原任务；同键但不同 payload 或父任务返回 409。终态任务可用新键和 parent_id 重跑。

```mermaid
stateDiagram-v2
  state "排队 queued" as queued
  state "运行 running" as running
  state "成功 succeeded" as succeeded
  state "失败 failed" as failed
  state "超时 timed_out" as timed_out
  state "中断 interrupted" as interrupted
  [*] --> queued
  queued --> running
  queued --> interrupted
  running --> succeeded
  running --> failed
  running --> timed_out
  running --> interrupted
```

**实现：** 串行进程组执行现有 CLI；超时向所属进程组发送信号；SQLite 持久化状态，重启将未完成任务置为 interrupted。仅暴露已生成 JSON。SDK 对临时传输失败和 502/503/504 使用同一键重试。

```python
import os
from lakehouse_lab.sdk import LabClient
with LabClient("http://127.0.0.1:18080", os.environ["LAB_API_ADMIN_TOKEN"]) as client:
    job = client.submit("snapshot", table="lab.ods.orders", key="inspect-initial")
    result = client.wait(job["id"], timeout=60)
    if result["state"] == "succeeded":
        print(client.report(job["id"], "metadata-inspector.json"))
```

使用 `PYTHONPATH=src uv run --env-file .env python`。执行 `make api-test` 须使用刚播种的新卷（make up seed 后未 ingest），验证真实 TCP/Uvicorn、SDK、首次入湖、增量重放及快照。关注重复提交、不同 payload 冲突、状态持久性和超时重跑。分布式调度、TLS 终止及生产级多租户授权仍为规划。

[API](../src/lakehouse_lab/api.py) · [SDK](../src/lakehouse_lab/sdk.py) · [契约测试](../tests/test_api.py) · [真实测试](../tests/test_api_live.py) · [原始证据](../evidence/api-real-ingest-replay.json)
