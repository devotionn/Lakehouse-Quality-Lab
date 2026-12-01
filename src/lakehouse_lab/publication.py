"""Publish immutable multi-table snapshot pointers together with the checkpoint."""

from __future__ import annotations

import json
from typing import Any
from .runtime import db, safe_table
from .dataset import ENTITIES


def ensure_manifest_store(cursor: Any) -> None:
    # MySQL DDL implicitly commits, so execute before the publication transaction.
    cursor.execute("""CREATE TABLE IF NOT EXISTS publication_manifests (
      slot INT NOT NULL, watermark BIGINT NOT NULL, content JSON NOT NULL,
      PRIMARY KEY (slot,watermark)) ENGINE=InnoDB""")


def model_tables(slot: int) -> list[str]:
    from .pipeline import namespace

    dwd, dws, ads = (namespace(layer, slot) for layer in ("dwd", "dws", "ads"))
    return [f"lab.ods.{entity}" for entity in ENTITIES] + [
        f"{dwd}.order_state",
        f"{dwd}.orders",
        f"{dws}.city_day",
        f"{dws}.driver_day",
        f"{ads}.operations",
    ]


def capture(spark: Any, slot: int, watermark: int) -> dict:
    snapshots = {}
    tables = model_tables(slot)
    if slot == 2 and watermark > 0:
        tables.append("lab.ods.live_cdc_events")
    for table in tables:
        spark.sql(f"REFRESH TABLE {table}")
        snapshot = spark.sql(f"SELECT snapshot_id FROM {table}.refs WHERE name='main'").first()
        if snapshot is None:
            raise RuntimeError(f"No committed snapshot: {table}")
        snapshots[table] = int(snapshot.snapshot_id)
    return {"format": 1, "slot": slot, "watermark": watermark, "snapshots": snapshots}


def store_manifest(cursor: Any, manifest: dict) -> None:
    cursor.execute(
        "INSERT INTO publication_manifests VALUES (%s,%s,%s)",
        (manifest["slot"], manifest["watermark"], json.dumps(manifest, sort_keys=True)),
    )


def read_manifest(slot: int = 1, watermark: int | None = None) -> dict:
    with db() as conn, conn.cursor() as cur:
        if watermark is None:
            cur.execute(
                """SELECT m.content FROM publication_manifests m
              JOIN checkpoint c ON c.id=m.slot AND c.seq=m.watermark WHERE m.slot=%s""",
                (slot,),
            )
        else:
            cur.execute(
                "SELECT content FROM publication_manifests WHERE slot=%s AND watermark=%s",
                (slot, watermark),
            )
        row = cur.fetchone()
        if row is None:
            raise LookupError("No manifest at requested published checkpoint")
        return json.loads(row[0])


def pinned_table(manifest: dict, table: str) -> str:
    safe_table(table)
    snapshot = manifest["snapshots"][table]
    if isinstance(snapshot, bool) or not isinstance(snapshot, int) or snapshot <= 0:
        raise ValueError("Invalid snapshot ID")
    return f"{table} VERSION AS OF {snapshot}"
