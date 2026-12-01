"""A serialized publisher for a frozen source. Each Iceberg table commits independently."""

import json
import time
from typing import Any
from uuid import uuid4
from .dataset import ENTITIES
from .runtime import evidence, jdbc_table, writer_lock

STATE = "lab.dwd.order_state"


def full_load(spark: Any) -> None:
    with writer_lock() as conn, conn.cursor() as cur:
        cur.execute("SELECT n FROM seed_config WHERE id=1")
        if not cur.fetchone():
            raise ValueError("Seed the source first")
        cur.execute("SELECT seq FROM checkpoint WHERE id=1")
        if cur.fetchone():
            return
        for ns in ("ods", "dwd", "dws", "ads"):
            spark.sql(f"CREATE NAMESPACE IF NOT EXISTS lab.{ns}")
        for name in ENTITIES:
            jdbc_table(spark, name).writeTo("lab.ods." + name).using("iceberg").tableProperty(
                "format-version", "2"
            ).createOrReplace()
        spark.sql(f"""CREATE OR REPLACE TABLE {STATE} USING iceberg TBLPROPERTIES ('format-version'='2') AS
            SELECT id,trip_id,amount_cents,status,CAST(0 AS BIGINT) version,false deleted FROM lab.ods.orders""")
        refresh_layers(spark)
        cur.execute("INSERT INTO checkpoint VALUES (1,0)")
        conn.commit()
        evidence("full-load", {"run_id": str(uuid4()), "tables": list(ENTITIES), "watermark": 0})


def refresh_layers(spark: Any) -> None:
    # LEFT JOIN deliberately retains CDC orders whose trip has not arrived.
    models = {
        "dwd.orders": f"""SELECT o.id,o.trip_id,t.city_id,t.driver_id,t.service_day,o.amount_cents,o.status,
                CASE WHEN o.status='paid' THEN o.amount_cents ELSE 0 END AS paid_cents
                FROM {STATE} o LEFT JOIN lab.ods.trips t ON t.id=o.trip_id WHERE NOT o.deleted""",
        "dws.city_day": "SELECT city_id,service_day,count(*) orders,sum(paid_cents) paid_cents FROM lab.dwd.orders GROUP BY city_id,service_day",
        "dws.driver_day": "SELECT driver_id,service_day,count(*) orders,sum(paid_cents) paid_cents FROM lab.dwd.orders GROUP BY driver_id,service_day",
        "ads.operations": "SELECT sum(orders) orders,sum(paid_cents) paid_cents FROM lab.dws.city_day",
    }
    for name, query in models.items():
        spark.sql(f"CREATE OR REPLACE TABLE lab.{name} USING iceberg AS {query}")


def merge_events(spark: Any, low: int, high: int) -> None:
    # Frozen synthetic event log. Pick the highest logical version, not the last arrival.
    spark.sql(f"""MERGE INTO {STATE} t USING (
      SELECT * FROM (SELECT *, row_number() OVER(PARTITION BY id ORDER BY version DESC,seq DESC) AS rn
      FROM lab.ods.cdc_events WHERE seq>{int(low)} AND seq<={int(high)}) ranked WHERE rn=1) s
      ON t.id=s.id
      WHEN MATCHED AND s.version>t.version THEN UPDATE SET amount_cents=s.amount_cents,
        status=s.status,version=s.version,deleted=(s.op='D')
      WHEN NOT MATCHED THEN INSERT (id,trip_id,amount_cents,status,version,deleted)
        VALUES(s.id,s.id,s.amount_cents,s.status,s.version,s.op='D')""")


def replay(spark: Any, high: int, *, fail_after_commit: bool = False, retries: int = 1) -> None:
    if retries < 1 or high < 1:
        raise ValueError("positive watermark and attempts required")
    run = str(uuid4())
    for attempt in range(1, retries + 1):
        audit: dict[str, Any] = {"run_id": run, "attempt": attempt, "high": high}
        try:
            with writer_lock() as conn, conn.cursor() as cur:
                cur.execute("SELECT seq FROM checkpoint WHERE id=1")
                checkpoint = cur.fetchone()
                if checkpoint is None:
                    raise ValueError("Run the full load first")
                low = int(checkpoint[0])
                audit.update(low=low, batch_id=f"mock:{low}:{high}")
                if high > low:
                    cur.execute("SELECT MAX(seq) FROM cdc_events")
                    ceiling = cur.fetchone()
                    if ceiling is None or high > ceiling[0]:
                        raise ValueError("Watermark exceeds the frozen source")
                    merge_events(spark, low, high)
                    if fail_after_commit and attempt == 1:
                        raise ConnectionError("injected: commit succeeded before acknowledgement")
                    refresh_layers(spark)
                    cur.execute("UPDATE checkpoint SET seq=%s WHERE id=1", (high,))
                    conn.commit()
                audit["status"] = "completed" if high > low else "already_applied"
            return
        except ConnectionError as exc:
            audit.update(status="retryable_failure", error=str(exc))
            if attempt == retries:
                raise
            time.sleep(0.1 * attempt)
        except Exception as exc:
            audit.update(status="failed", error_type=type(exc).__name__)
            raise
        finally:
            evidence(f"replay-{run}-{attempt}", audit)
            print(json.dumps(audit), flush=True)
