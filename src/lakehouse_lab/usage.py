"""Experimental accounting from observed usage and explicit hypothetical rates."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Usage:
    tenant: str
    run_id: str
    query_seconds: Decimal
    scanned_bytes: int | None = None
    stored_bytes: int | None = None


def estimate(record: Usage, per_second: Decimal, per_gib_scanned: Decimal) -> dict:
    if not record.tenant or not record.run_id:
        raise ValueError("Invalid usage record")
    if any(
        not value.is_finite() or value < 0
        for value in (record.query_seconds, per_second, per_gib_scanned)
    ):
        raise ValueError("Usage and rates must be finite and nonnegative")
    if any(n is not None and n < 0 for n in (record.scanned_bytes, record.stored_bytes)):
        raise ValueError("Negative byte count")
    compute = record.query_seconds * per_second
    scan = (
        Decimal(record.scanned_bytes) / Decimal(2**30) * per_gib_scanned
        if record.scanned_bytes is not None
        else None
    )
    return {
        "experimental": True,
        "tenant": record.tenant,
        "run_id": record.run_id,
        "query_seconds": str(record.query_seconds),
        "scanned_bytes": record.scanned_bytes,
        "stored_bytes": record.stored_bytes,
        "hypothetical_compute_cost": str(compute),
        "hypothetical_scan_cost": str(scan) if scan is not None else None,
        "total_cost": str(compute + scan) if scan is not None else None,
    }
