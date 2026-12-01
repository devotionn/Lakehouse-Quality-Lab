"""A serialized publisher for a frozen source. Each Iceberg table commits independently."""

import json
import time
from typing import Any
from uuid import uuid4
from .dataset import ENTITIES
from .runtime import evidence, jdbc_table, writer_lock
from .publication import capture, store_manifest, ensure_manifest_store


def namespace(layer: str, slot: int) -> str:
    if layer not in ("dwd", "dws", "ads") or not 1 <= slot < 2**31:
        raise ValueError("Invalid publication namespace")
    return "lab." + (layer if slot == 1 else f"qa_{slot}_{layer}")


def initialize_models(spark: Any, slot: int) -> None:
    for layer in ("dwd", "dws", "ads"):
        spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {namespace(layer, slot)}")
    state = namespace("dwd", slot) + ".order_state"
    spark.sql(f"""CREATE OR REPLACE TABLE {state} USING iceberg TBLPROPERTIES ('format-version'='2') AS
        SELECT id,trip_id,amount_cents,status,CAST(0 AS BIGINT) version,false deleted FROM lab.ods.orders""")
    refresh_layers(spark, slot)


def full_load(spark: Any) -> None:
    with writer_lock() as conn, conn.cursor() as cur:
        ensure_manifest_store(cur)
        cur.execute("SELECT n FROM seed_config WHERE id=1")
        if not cur.fetchone():
            raise ValueError("Seed the source first")
        cur.execute("SELECT seq FROM checkpoint WHERE id=1")
        if cur.fetchone():
            return
        spark.sql("CREATE NAMESPACE IF NOT EXISTS lab.ods")
        for name in ENTITIES:
            jdbc_table(spark, name).writeTo("lab.ods." + name).using("iceberg").tableProperty(
                "format-version", "2"
            ).createOrReplace()
        initialize_models(spark, 1)
        manifest = capture(spark, 1, 0)
        store_manifest(cur, manifest)
        cur.execute("INSERT INTO checkpoint VALUES (1,0)")
        conn.commit()
        evidence("manifest-1-0", manifest)
        evidence("full-load", {"run_id": str(uuid4()), "tables": list(ENTITIES), "watermark": 0})


def refresh_layers(spark: Any, slot: int) -> None:
    # LEFT JOIN deliberately retains CDC orders whose trip has not arrived.
    dwd, dws, ads = (namespace(layer, slot) for layer in ("dwd", "dws", "ads"))
    models = {
        f"{dwd}.orders": f"""SELECT o.id,o.trip_id,t.city_id,t.driver_id,t.service_day,o.amount_cents,o.status,
                CASE WHEN o.status='paid' THEN o.amount_cents ELSE 0 END AS paid_cents
                FROM {dwd}.order_state o LEFT JOIN lab.ods.trips t ON t.id=o.trip_id WHERE NOT o.deleted""",
        f"{dws}.city_day": f"SELECT city_id,service_day,count(*) orders,sum(paid_cents) paid_cents FROM {dwd}.orders GROUP BY city_id,service_day",
        f"{dws}.driver_day": f"SELECT driver_id,service_day,count(*) orders,sum(paid_cents) paid_cents FROM {dwd}.orders GROUP BY driver_id,service_day",
        f"{ads}.operations": f"SELECT sum(orders) orders,sum(paid_cents) paid_cents FROM {dws}.city_day",
    }
    for name, query in models.items():
        spark.sql(f"CREATE OR REPLACE TABLE {name} USING iceberg AS {query}")


def merge_events(spark: Any, low: int, high: int, slot: int, feed: str = "cdc_events") -> None:
    # Frozen synthetic event log. Pick the highest logical version, not the last arrival.
    # Refresh the bounded outbox window from MySQL, including new arrivals after full load.
    if feed not in ("cdc_events", "live_cdc_events"):
        raise ValueError("Unknown change feed")
    delta = jdbc_table(spark, feed).where(f"seq>{int(low)} AND seq<={int(high)}")
    delta.createOrReplaceTempView("lql_delta")
    spark.sql(f"""MERGE INTO lab.ods.{feed} t USING lql_delta s ON t.seq=s.seq
        WHEN NOT MATCHED THEN INSERT *""")
    state = namespace("dwd", slot) + ".order_state"
    spark.sql(f"""MERGE INTO {state} t USING (
      SELECT * FROM (SELECT *, row_number() OVER(PARTITION BY id ORDER BY version DESC,seq DESC) AS rn
      FROM lab.ods.{feed} WHERE seq>{int(low)} AND seq<={int(high)}) ranked WHERE rn=1) s
      ON t.id=s.id
      WHEN MATCHED AND s.version>t.version THEN UPDATE SET amount_cents=s.amount_cents,
        status=s.status,version=s.version,deleted=(s.op='D')
      WHEN NOT MATCHED THEN INSERT (id,trip_id,amount_cents,status,version,deleted)
        VALUES(s.id,s.id,s.amount_cents,s.status,s.version,s.op='D')""")


def replay(
    spark: Any,
    high: int,
    *,
    fail_after_commit: bool = False,
    before_checkpoint: bool = False,
    retries: int = 1,
    slot: int = 1,
    feed: str = "cdc_events",
) -> None:
    if retries < 1 or high < 1:
        raise ValueError("positive watermark and attempts required")
    if feed not in ("cdc_events", "live_cdc_events") or (slot == 2) != (feed == "live_cdc_events"):
        raise ValueError("The live source uses its own reserved publication slot")
    run = str(uuid4())
    for attempt in range(1, retries + 1):
        audit: dict[str, Any] = {"run_id": run, "attempt": attempt, "high": high}
        try:
            with writer_lock() as conn, conn.cursor() as cur:
                ensure_manifest_store(cur)
                cur.execute("SELECT seq FROM checkpoint WHERE id=%s", (slot,))
                checkpoint = cur.fetchone()
                if checkpoint is None:
                    raise ValueError("Run the full load first")
                low = int(checkpoint[0])
                audit.update(low=low, batch_id=f"{feed}:{slot}:{low}:{high}", feed=feed)
                if high > low:
                    cur.execute(f"SELECT MAX(seq) FROM {feed}")
                    ceiling = cur.fetchone()
                    if ceiling is None or high > ceiling[0]:
                        raise ValueError("Watermark exceeds the frozen source")
                    merge_events(spark, low, high, slot, feed)
                    if fail_after_commit and attempt == 1:
                        raise ConnectionError("injected: commit succeeded before acknowledgement")
                    refresh_layers(spark, slot)
                    if before_checkpoint and attempt == 1:
                        raise ConnectionError("injected: model writes succeeded before checkpoint")
                    manifest = capture(spark, slot, high)
                    store_manifest(cur, manifest)
                    cur.execute("UPDATE checkpoint SET seq=%s WHERE id=%s", (high, slot))
                    conn.commit()
                    evidence(f"manifest-{slot}-{high}", manifest)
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
