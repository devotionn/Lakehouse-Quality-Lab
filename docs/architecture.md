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

The publisher holds a MySQL advisory lock to serialize full load and replay. The source outbox window is (low, high]; logical versions choose the winning event per business key. Tombstones prevent stale resurrection. Publication commits one table at a time, then advances the checkpoint. A retry rebuilds downstream tables. Independent table readers can see mixed publication stages during a run. Readers requiring a consistent business cut need a published multi-table snapshot manifest; this remains Planned.

The source fixture is frozen during a full load. The mock outbox contract requires durable, monotonic committed offsets. General binlog/GTID capture and arbitrary concurrent operational transactions require a real CDC adapter. A full load can restart before the initial checkpoint. A repeated successful full-load command reuses that seed's existing publication.

See the [decision record](adr/0001-local-first.md) and [test matrix](test-strategy.md).
