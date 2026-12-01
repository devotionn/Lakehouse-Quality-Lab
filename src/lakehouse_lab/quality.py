"""A rule returns one row per mismatch. Counts and sampling stay inside the engine."""

from __future__ import annotations
import json
import re
import sqlite3
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Protocol
from uuid import uuid4
import yaml


class Queries(Protocol):
    def fetch(self, query: str, limit: int) -> list[dict[str, Any]]: ...


class SparkQueries:
    def __init__(self, spark: Any):
        self.spark = spark

    def fetch(self, query: str, limit: int) -> list[dict[str, Any]]:
        return [r.asDict(recursive=True) for r in self.spark.sql(query).take(limit)]


class SqliteQueries:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def fetch(self, query: str, limit: int) -> list[dict[str, Any]]:
        cursor = self.conn.execute(query)
        return [
            dict(zip([col[0] for col in cursor.description], r, strict=True))
            for r in cursor.fetchmany(limit)
        ]


@dataclass(frozen=True)
class RuleResult:
    rule_id: str
    rule_name: str
    dataset: str
    severity: str
    status: str
    expected: Any
    actual: Any
    mismatch_count: int | None
    sampled_mismatches: list[dict[str, Any]]
    execution_time: float
    evidence_path: str
    run_id: str


class Validator(Protocol):
    def validate(self, engine: Queries, rule: dict, run: str, out: Path) -> RuleResult: ...


class SqlValidator:
    def validate(self, engine: Queries, rule: dict, run: str, out: Path) -> RuleResult:
        start = time.monotonic()
        sql = rule["sql"].strip()
        if not re.match(r"^(SELECT|WITH)\b", sql, re.I) or ";" in sql:
            raise ValueError("One trusted read-only comparison query per rule")
        path = out / (rule["id"] + ".json")
        mismatch = None
        sample: list[dict[str, Any]] = []
        actual: Any
        try:
            mismatch = int(engine.fetch(f"SELECT COUNT(*) AS n FROM ({sql}) violations", 1)[0]["n"])
            if mismatch:
                sample = engine.fetch(f"SELECT * FROM ({sql}) violations LIMIT 5", 5)
            status = "FAIL" if mismatch else "PASS"
            actual = mismatch
        except Exception as exc:
            status = "ERROR"
            actual = {"type": type(exc).__name__, "message": str(exc)}
        result = RuleResult(
            rule["id"],
            rule["name"],
            rule["dataset"],
            rule.get("severity", "error"),
            status,
            0,
            actual,
            mismatch,
            sample,
            time.monotonic() - start,
            str(path),
            run,
        )
        path.write_text(json.dumps({**asdict(result), "sql": sql}, indent=2, default=str) + "\n")
        return result


def evaluate(
    engine: Queries, config: Path, directory: Path, validator: Validator | None = None
) -> list[RuleResult]:
    rules = yaml.safe_load(config.read_text())["rules"]
    ids = [r["id"] for r in rules]
    if (
        not ids
        or len(ids) != len(set(ids))
        or not all(re.fullmatch(r"[a-z][a-z0-9_]*", i) for i in ids)
    ):
        raise ValueError("Rules require distinct lowercase identifiers")
    run = uuid4().hex
    out = directory / run
    out.mkdir(parents=True)
    impl = validator or SqlValidator()
    return [impl.validate(engine, r, run, out) for r in rules]


def spark_digest(fields: dict[str, str]) -> str:
    """Canonical named fields sorted by name. Schema determines the type of each slot."""
    values = []
    for name, kind in sorted(fields.items()):
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            raise ValueError(name)
        forms = {
            "string": f"trim({name})",
            "decimal": f"cast(cast({name} as decimal(38,4)) as string)",
            "timestamp": f"date_format({name},'yyyy-MM-dd HH:mm:ss.SSSSSS')",
            "long": f"cast({name} as string)",
        }
        if kind not in forms:
            raise ValueError(kind)
        values.append(forms[kind])
    if not values:
        raise ValueError("Empty digest schema")
    return f"sha2(to_json(array({','.join(values)})),256)"


def hash_reconciliation(left: str, right: str, fields: dict[str, str], buckets: int = 32) -> str:
    from .runtime import safe_table

    if not 1 <= buckets <= 4096:
        raise ValueError("buckets outside 1..4096")
    key = spark_digest(fields)

    # Compare multiplicities per digest within each bucket. Duplicates cannot cancel by XOR.
    def group(table: str) -> str:
        return f"SELECT pmod(xxhash64(h),{buckets}) bucket,h,count(*) n FROM (SELECT {key} h FROM {safe_table(table)}) x GROUP BY bucket,h"

    return f"""WITH a AS ({group(left)}), b AS ({group(right)})
       SELECT coalesce(a.bucket,b.bucket) bucket,coalesce(a.h,b.h) digest,a.n expected,b.n actual
       FROM a FULL OUTER JOIN b ON a.bucket=b.bucket AND a.h=b.h WHERE NOT (a.n <=> b.n)"""
