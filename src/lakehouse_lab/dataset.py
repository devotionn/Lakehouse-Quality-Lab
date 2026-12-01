"""Synthetic mobility workload. Rows are addressable by key, independent of batch size."""

import csv
import json
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

Row = dict[str, Any]
# MySQL source schema. Times are UTC and money is integer cents.
ENTITIES = {
    "cities": "id BIGINT PRIMARY KEY, name VARCHAR(40)",
    "users": "id BIGINT PRIMARY KEY, city_id BIGINT",
    "drivers": "id BIGINT PRIMARY KEY, city_id BIGINT",
    "vehicles": "id BIGINT PRIMARY KEY, driver_id BIGINT",
    "trips": "id BIGINT PRIMARY KEY, user_id BIGINT, driver_id BIGINT, vehicle_id BIGINT, city_id BIGINT, service_day DATE",
    "orders": "id BIGINT PRIMARY KEY, trip_id BIGINT, amount_cents BIGINT, status VARCHAR(12)",
    "payments": "id BIGINT PRIMARY KEY, order_id BIGINT, paid_cents BIGINT",
    "gps_events": "id BIGINT PRIMARY KEY, trip_id BIGINT, lat_e6 BIGINT, lon_e6 BIGINT",
    "cdc_events": "seq BIGINT PRIMARY KEY, event_id BIGINT, id BIGINT, version BIGINT, op VARCHAR(8), amount_cents BIGINT, status VARCHAR(12)",
}
FAULTS = (
    "duplicate_pk",
    "null",
    "amount",
    "enum",
    "dirty",
    "time",
    "out_of_order",
    "late",
    "type",
    "missing",
    "foreign_key",
    "duplicate_cdc",
)


def _validate(size: int, seed: int) -> None:
    if size < 1 or seed < 0:
        raise ValueError("size must be positive and seed nonnegative")


def amount(i: int, seed: int) -> int:
    return 101 + (i * 13 + seed) % 10000


def golden(size: int, seed: int) -> dict[str, int]:
    _validate(size, seed)
    # Independent reduction over business keys. No reuse of SQL or generated rows.
    gross = sum(101 + (13 * k + seed) % 10000 for k in range(1, size + 1))
    cancelled = sum(101 + (13 * k + seed) % 10000 for k in range(7, size + 1, 7))
    return {"orders": size, "gross_cents": gross, "paid_cents": gross - cancelled}


def records(entity: str, size: int, seed: int) -> Iterator[Row]:
    _validate(size, seed)
    if entity not in ENTITIES:
        raise ValueError(entity)
    if entity == "cdc_events":
        # Two deliveries of version 2, stale version 1, delete, reinsert, append.
        for seq, (key, version, op, eid) in enumerate(
            [
                (1, 2, "U", 1),
                (1, 2, "U", 1),
                (1, 1, "U", 2),
                (1, 3, "D", 3),
                (1, 4, "I", 4),
                (size + 1, 1, "I", 5),
            ],
            1,
        ):
            yield dict(
                seq=seq,
                event_id=eid,
                id=key,
                version=version,
                op=op,
                amount_cents=900 + version,
                status="paid",
            )
        return
    drivers = max(1, size // 8)
    users = max(1, size // 3)
    n = {"cities": 4, "users": users, "drivers": drivers, "vehicles": drivers}.get(entity, size)
    for i in range(1, n + 1):
        city = 1 + (i + seed) % 4
        driver = 1 + (i - 1) % drivers
        if entity == "cities":
            yield dict(id=i, name=f"City-{i}")
        elif entity in ("users", "drivers"):
            yield dict(id=i, city_id=city)
        elif entity == "vehicles":
            yield dict(id=i, driver_id=driver)
        elif entity == "trips":
            yield dict(
                id=i,
                user_id=1 + (i - 1) % users,
                driver_id=driver,
                vehicle_id=driver,
                city_id=city,
                service_day=str(date(2025, 1, 1) + timedelta(days=(i - 1) % 28)),
            )
        elif entity == "orders":
            yield dict(
                id=i,
                trip_id=i,
                amount_cents=amount(i, seed),
                status="cancelled" if i % 7 == 0 else "paid",
            )
        elif entity == "payments":
            yield dict(id=i, order_id=i, paid_cents=0 if i % 7 == 0 else amount(i, seed))
        else:
            yield dict(id=i, trip_id=i, lat_e6=32000000 + i % 500, lon_e6=119000000 + i % 600)


def injected(entity: str, size: int, seed: int, fault: str | None) -> Iterator[Row]:
    if fault and fault not in FAULTS:
        raise ValueError(fault)
    changes = {
        ("orders", "null"): ("status", None),
        ("orders", "amount"): ("amount_cents", -1),
        ("orders", "enum"): ("status", "invalid"),
        ("orders", "dirty"): ("status", " paid "),
        ("orders", "type"): ("amount_cents", "broken"),
        ("orders", "foreign_key"): ("trip_id", -1),
        ("trips", "time"): ("service_day", "2025-13-99"),
        ("trips", "late"): ("service_day", "2010-01-01"),
    }
    stream = records(entity, size, seed)
    if (entity, fault) == ("cdc_events", "out_of_order"):
        first, second = next(stream), next(stream)
        yield second
        yield first
    for i, row in enumerate(stream):
        if i == 0:
            if (entity, fault) == ("payments", "missing"):
                continue
            if (entity, fault) in [("orders", "duplicate_pk"), ("cdc_events", "duplicate_cdc")]:
                yield row.copy()
            if fault and (entity, fault) in changes:
                field, value = changes[(entity, fault)]
                row[field] = value
        yield row


def export(directory: Path, size: int, seed: int, fault: str | None = None) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name in ENTITIES:
        with (
            (directory / f"{name}.jsonl").open("w") as js,
            (directory / f"{name}.csv").open("w", newline="") as cs,
        ):
            fields = [col.split()[0] for col in ENTITIES[name].split(", ")]
            writer = csv.DictWriter(cs, fieldnames=fields)
            writer.writeheader()
            for row in injected(name, size, seed, fault):
                js.write(json.dumps(row, sort_keys=True) + "\n")
                writer.writerow(row)
    (directory / "golden.json").write_text(json.dumps(golden(size, seed), sort_keys=True) + "\n")
