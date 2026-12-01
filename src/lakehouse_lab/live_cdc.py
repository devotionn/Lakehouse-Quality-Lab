"""Transactional trigger-based CDC for the isolated live_orders source.

The sequence row is held until commit. This deliberately serializes producers
so a reader cannot advance over a lower, uncommitted sequence.
"""

from typing import Any

from .dataset import ENTITIES
from .pipeline import initialize_models, replay
from .publication import capture, ensure_manifest_store, store_manifest
from .runtime import writer_lock, jdbc_table, db, evidence

LIVE_SLOT = 2


def setup(spark: Any) -> None:
    with writer_lock() as conn, conn.cursor() as cur:
        ensure_manifest_store(cur)
        cur.execute("SELECT seq FROM checkpoint WHERE id=1")
        if not cur.fetchone():
            raise ValueError("Run the core full load first")
        cur.execute("CREATE TABLE IF NOT EXISTS live_orders LIKE orders")
        cur.execute(
            f"CREATE TABLE IF NOT EXISTS live_cdc_events ({ENTITIES['cdc_events']}) ENGINE=InnoDB"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS live_cdc_clock (id INT PRIMARY KEY, seq BIGINT NOT NULL) ENGINE=InnoDB"
        )
        cur.execute(
            "CREATE TABLE IF NOT EXISTS live_cdc_versions (id BIGINT PRIMARY KEY, version BIGINT NOT NULL) ENGINE=InnoDB"
        )
        cur.execute("SELECT seq FROM live_cdc_clock WHERE id=1")
        if cur.fetchone() is None:
            cur.execute("INSERT INTO live_orders SELECT * FROM orders")
            cur.execute("INSERT INTO live_cdc_clock VALUES (1,0)")
            conn.commit()
        for action, row, op in (
            ("INSERT", "NEW", "I"),
            ("UPDATE", "NEW", "U"),
            ("DELETE", "OLD", "D"),
        ):
            # Fixed identifiers and a stable key/trip mapping define this feed.
            guard = ""
            if action != "DELETE":
                guard = f"""IF {row}.id <> {row}.trip_id OR {row}.trip_id IS NULL THEN
                  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='live_orders requires trip_id=id'; END IF;"""
            if action == "UPDATE":
                guard += """IF NEW.id <> OLD.id THEN SIGNAL SQLSTATE '45000'
                           SET MESSAGE_TEXT='live_orders primary key is immutable'; END IF;"""
            cur.execute(f"""CREATE TRIGGER IF NOT EXISTS capture_live_{action.lower()}
              AFTER {action} ON live_orders FOR EACH ROW
              BEGIN
                {guard}
                UPDATE live_cdc_clock SET seq=seq+1 WHERE id=1;
                INSERT INTO live_cdc_versions VALUES ({row}.id,1)
                  ON DUPLICATE KEY UPDATE version=version+1;
                INSERT INTO live_cdc_events
                  SELECT c.seq,c.seq,{row}.id,v.version,'{op}',{row}.amount_cents,{row}.status
                  FROM live_cdc_clock c JOIN live_cdc_versions v ON v.id={row}.id WHERE c.id=1;
              END""")
        cur.execute("SELECT seq FROM checkpoint WHERE id=%s", (LIVE_SLOT,))
        if cur.fetchone() is not None:
            return
        jdbc_table(spark, "live_cdc_events").where("1=0").writeTo("lab.ods.live_cdc_events").using(
            "iceberg"
        ).createOrReplace()
        initialize_models(spark, LIVE_SLOT)
        manifest = capture(spark, LIVE_SLOT, 0)
        store_manifest(cur, manifest)
        cur.execute("INSERT INTO checkpoint VALUES (%s,0)", (LIVE_SLOT,))
        conn.commit()
        evidence("live-cdc-initialized", manifest)


def sync(spark: Any, high: int | None = None, *, fail_after_commit: bool = False) -> int:
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT seq FROM live_cdc_clock WHERE id=1")
        row = cur.fetchone()
        if row is None:
            raise ValueError("Initialize the live CDC source")
        ceiling = int(row[0])
    target = ceiling if high is None else high
    if target:
        replay(
            spark,
            target,
            slot=LIVE_SLOT,
            feed="live_cdc_events",
            fail_after_commit=fail_after_commit,
        )
    return target
