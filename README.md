# Lakehouse Quality Lab

[Documentation index](docs/index.md) · [Data flow](docs/data-flow.zh-CN.md) · [Checkpoints and recovery](docs/checkpoint.zh-CN.md) · [Testing handbook](docs/testing.zh-CN.md)

[Phase 2 engineering audit, commands and execution evidence](docs/phase2.md)

Phase 2 adds verified external engine, API, distributed recovery, metadata governance and CDC workloads. See [actual results](docs/evidence-index.md), [API / SDK](docs/api.md), and [real model evaluation](docs/ai-evaluation.md).

[中文说明](README.zh-CN.md) · [Execution status](docs/implementation-status.md) · [Scenario index](docs/test-strategy.md) · [Compatibility](docs/compatibility-matrix.md)

An executable regression lab for lakehouse storage and data pipelines. A seeded mobility workload enters MySQL, Spark reads it through JDBC and commits Iceberg v2 tables to MinIO. A separate Spark process queries the tables, compares them with a deterministic oracle and checks that the catalog points to actual objects. The default workload has 1,000 orders. The first successful container acceptance run includes its test output and downloadable evidence. [CI run](https://github.com/devotionn/Lakehouse-Quality-Lab/actions/runs/46607858667)

## Run the minimal lab

Use Linux or macOS with Python 3.11/3.12, uv, GNU Make, Java 17/21 and Docker Compose v2 with `--wait`. Java 21 and Python 3.12 are the tested baseline. On Windows run from the WSL2 filesystem with Docker Desktop integration. The host runs Spark local[2]. Only MySQL and MinIO stay in containers.

```sh
make doctor
make bootstrap
make up
make seed
make ingest
make smoke
make test
make integration
make report
make down
```

Open `artifacts/allure-report/index.html` through a local HTTP server. The first bootstrap downloads PySpark and versioned JVM artifacts pinned by SHA-256. The MinIO container builds from a pinned source archive. Allow several GiB for downloads and build cache. Services listen on loopback. Bootstrap generates random local credentials; retain the same .env when reusing volumes.

| Operation | Command and effect |
|---|---|
| Fast development | `uv sync --frozen && make lint test` runs deterministic controls without Docker or credentials. |
| File-backed Iceberg | `make bootstrap iceberg` writes and reads real Iceberg files on local disk. |
| Baseline DQ | `make quality` compares ODS, DWD and DWS immediately after a full load. |
| Incremental replay | `make replay` publishes the synthetic MySQL outbox through sequence 6. Subsequent replays preserve logical state. |
| Inspect | `PYTHONPATH=src uv run --env-file .env python -m lakehouse_lab.cli inspect` records actual metadata, snapshots, manifests and file samples. |
| Data export | `PYTHONPATH=src uv run python -m lakehouse_lab.cli export --size 10000 --seed 7 --fault amount` emits CSV, JSON Lines and the clean oracle. |
| Minimal / extended / full | After startup, use `make suite MODE=minimal`, `extended` or `full`. Extended adds Paimon, offline AI evaluation and benchmarks. Full also interrupts and restores the two owned Compose dependencies. |
| Scale | Set `LAB_SIZE` and `LAB_SEED` in .env before first seed. 1K, 10K, 100K and 1M are valid sizes. Seeding refuses to mix populations on existing volumes. |
| Stop / erase | `make down` keeps the data. `make reset` removes this Compose project's volumes. |

Raw evidence lives under `artifacts/`. CI runs publish downloadable evidence artifacts. Review [known limits](docs/implementation-status.md) before interpreting a passing job. License selection is pending.
