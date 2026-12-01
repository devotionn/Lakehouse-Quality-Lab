# Management API and SDK

Run `make bootstrap`, `make up`, `make seed`, then `make api`. Uvicorn
binds 127.0.0.1:18080. Bootstrap generates separate admin and reader tokens.
Use a single supervisor per artifacts/api directory. A file lock prevents
parallel supervisors. OpenAPI is available at /docs.

| Method | Path | Identity |
|---|---|---|
| POST | /jobs | admin |
| GET | /jobs/{id} | admin or reader |
| POST | /jobs/{id}/rerun | admin |
| GET | /rules | admin or reader |
| GET | /jobs/{id}/reports | admin or reader |
| GET | /jobs/{id}/report?name=... | admin or reader |

Jobs are restricted to ingest, replay (high), quality and snapshot (table).
Writes require Idempotency-Key. Same request/key returns the existing job;
changed payload or parent with the same key returns 409. Terminal jobs can
be rerun with a new key and parent_id.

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

Jobs run the existing CLI in a serialized process group. Timeout signals
the owned group. SQLite retains durable state; unfinished jobs become
interrupted on restart. Reports expose produced JSON only.
SDK retries transient transport and 502/503/504 with the same key.

```python
import os
from lakehouse_lab.sdk import LabClient
with LabClient("http://127.0.0.1:18080", os.environ["LAB_API_ADMIN_TOKEN"]) as client:
    job = client.submit("snapshot", table="lab.ods.orders", key="inspect-initial")
    result = client.wait(job["id"], timeout=60)
    if result["state"] == "succeeded":
        print(client.report(job["id"], "metadata-inspector.json"))
```

Use `PYTHONPATH=src uv run --env-file .env python`. `make api-test` requires
fresh seeded volumes (make up seed before any ingest) and proves real TCP/Uvicorn,
SDK, actual initial ingestion, incremental replay and snapshots. Distributed scheduling, TLS termination
and production multi-tenant authorization remain Planned.
