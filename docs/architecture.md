# Architecture

```mermaid
flowchart TD
  G["Deterministic records"] --> M["MySQL source and mock outbox"]
  G --> O["Golden oracle"]
  M --> S["Spark JDBC reader"]
  S --> I["Iceberg table commit"]
  I --> C["MySQL JDBC catalog"]
  I --> F["MinIO metadata and data objects"]
  M --> W["Monotonic source offset"]
  I --> D["DWD, DWS and ADS publication"]
  D --> W
  C --> Q["Separate Spark SQL reader"]
  F --> Q
  Q --> R["Pytest and SQL comparisons"]
  O --> R
```

MySQL stores source business tables, the mock CDC outbox, publisher checkpoints and the Iceberg catalog's pointer tables. MinIO stores the metadata JSON, manifest lists, manifest, data and delete files. The JDBC catalog manages pointer publication independently of filesystem rename semantics. Standalone file tests use a different catalog, backend and evidence label.

Each source order maps to one trip and one payment. ODS preserves raw input. DWD retains active orders and joins the trip dimensions. Late facts retain nullable dimensions. DWS calculates city/day and driver/day totals; ADS reads city/day totals. These are physical Iceberg tables. A source order's paid amount derives from its state; an independent quality rule compares this with the payments source.

The publisher holds a MySQL advisory lock to serialize full load and replay. The source outbox window is (low, high]; logical versions choose the winning event per business key. Tombstones prevent stale resurrection. Publication commits one table at a time, then inserts a snapshot manifest and advances the checkpoint in the same MySQL transaction. A retry rebuilds downstream tables. Independent head readers can see mixed publication stages during a run. Readers requiring a consistent business cut resolve each manifest snapshot using VERSION AS OF.

The source fixture is frozen during a full load. The mock outbox contract requires durable, monotonic committed offsets. The optional live-order adapter uses MySQL triggers and a locked sequence row to capture real committed changes into a separate outbox. General binlog/GTID capture remains planned. A full load can restart before the initial checkpoint. A repeated successful full-load command reuses that seed's existing publication.

## Phase 2 deployment boundaries

```mermaid
flowchart TD
  A["FastAPI + SDK"] --> J["SQLite job supervisor"]
  J --> W["Spark CLI writer"]
  M["MySQL transactional source"] --> W
  W --> C["JDBC catalog + manifest"]
  W --> O["MinIO Iceberg storage"]
  C --> R["Spark / Doris / Kyuubi reads"]
  O --> R
  M --> G["Gravitino metadata API"]
  W --> Q["Quality JSON evidence"]
  Q --> AI["AI evaluation"]
```

The Compose distributed profile runs a real Spark master and two independent workers. It uses a separate driver application and artifacts/distributed. Other optional profiles add the Doris query engine, Kyuubi gateway, or Gravitino source metadata catalog. See the [cross-engine and recovery diagrams](phase2.md).

See the [decision record](adr/0001-local-first.md) and [test matrix](test-strategy.md).
