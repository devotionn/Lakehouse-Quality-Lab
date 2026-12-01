"""Measure the actual JDBC ingestion and replay path on a fresh synthetic population."""

import os
import time
from pathlib import Path
from typing import Any

from .benchmark import environment, percentile, resource_sample
from .dataset import golden, amount
from .pipeline import full_load, replay
from .runtime import seed, spark_session, evidence, db
from .publication import read_manifest


def execute(n: int, seed_value: int, rounds: int = 3) -> dict:
    if n < 1 or rounds < 2:
        raise ValueError("positive scale and at least two query rounds")
    # This benchmark measures full ingestion, never a successful no-op.
    observations: list[dict[str, Any]] = []

    def timed(label, fn, rows=None):
        started = time.monotonic()
        actual = fn()
        elapsed = time.monotonic() - started
        observations.append(
            {
                "operation": label,
                "seconds": elapsed,
                "rows_per_second": rows / elapsed if rows is not None else None,
            }
        )
        return actual

    timed("seed_mysql", lambda: seed(n, seed_value), n)
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM checkpoint")
        row = cur.fetchone()
        assert row is not None
        if row[0]:
            raise ValueError("Capacity benchmark requires fresh volumes without a checkpoint")
    s = spark_session()
    pid = int(s._jvm.java.lang.ProcessHandle.current().pid())
    expected = golden(n, seed_value)
    try:
        before = resource_sample(pid)
        timed("actual_full_jdbc_ingestion", lambda: full_load(s), n)
        publication = read_manifest()

        def totals():
            return (
                s.sql(
                    "SELECT count(*) orders,sum(amount_cents) gross_cents,sum(paid_cents) paid_cents FROM lab.dwd.orders"
                )
                .first()
                .asDict()
            )

        for i in range(rounds):
            actual = timed("first_query" if i == 0 else "repeat_query", totals)
            assert actual == expected
        for i in range(rounds):

            def join():
                return s.sql("""SELECT count(*) n FROM lab.ods.orders o
                  JOIN lab.ods.trips t ON o.trip_id=t.id JOIN lab.ods.payments p ON p.order_id=o.id""").first()[
                    0
                ]

            assert timed("three_table_join", join) == n
        timed("mock_cdc_replay", lambda: replay(s, 6), 6)
        final = totals()
        expected_final = {
            "orders": n + 1,
            "gross_cents": expected["gross_cents"] - amount(1, seed_value) + 1805,
            "paid_cents": expected["paid_cents"] - amount(1, seed_value) + 1805,
        }
        assert final == expected_final
        stats = (
            s.sql("""SELECT count(*) files,sum(file_size_in_bytes) bytes,
          sum(CASE WHEN file_size_in_bytes<1048576 THEN 1 ELSE 0 END)/count(*) small_file_ratio
          FROM lab.dwd.orders.files""")
            .first()
            .asDict()
        )
        queries = [
            x["seconds"] for x in observations if x["operation"] in ("first_query", "repeat_query")
        ]
        record = {
            "rows": n,
            "seed": seed_value,
            "rounds": rounds,
            "backend": "mysql-minio/local[2]",
            "environment": environment(),
            "resource_limits": {
                "spark_driver": "1g",
                "spark_threads": 2,
                "mysql": "768MiB/1CPU",
                "minio": "640MiB/1CPU",
            },
            "cache_policy": "first query after ingestion; repeat queries in same JVM; OS/object caches not cleared",
            "before": expected,
            "after": final,
            "snapshot_manifest": publication,
            "files": stats,
            "process_before": before,
            "process_after": resource_sample(pid),
            "raw": observations,
            "query_percentiles_seconds": {
                str(p): percentile(queries, p) for p in (0.5, 0.95, 0.99)
            },
        }
        return record
    finally:
        s.stop()


if __name__ == "__main__":
    size = int(os.environ["LAB_SIZE"])
    root = Path(os.getenv("LAB_ARTIFACTS", f"artifacts/capacity/{size}"))
    os.environ["LAB_ARTIFACTS"] = str(root)
    os.environ["LAB_EVENT_LOG_DIR"] = str(root / "events")
    os.environ["LAB_RUN_LABEL"] = f"capacity-{size}"
    print(evidence("capacity", execute(size, int(os.environ["LAB_SEED"]))))
