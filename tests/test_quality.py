import sqlite3
from pathlib import Path

import pytest
from lakehouse_lab.dataset import FAULTS, ENTITIES, injected
from lakehouse_lab.quality import SqliteQueries, evaluate

pytestmark = [pytest.mark.unit, pytest.mark.data_quality]
CONFIG = Path("config/fixture-rules.yml")
TARGET = {
    "duplicate_pk": "primary_key",
    "null": "null_status",
    "amount": "amount_range",
    "enum": "enum",
    "dirty": "clean_label",
    "time": "calendar",
    "out_of_order": "event_version",
    "late": "freshness",
    "type": "type",
    "missing": "payment_presence",
    "foreign_key": "trip_fk",
    "duplicate_cdc": "delivery_seq",
}


@pytest.mark.parametrize("fault", [None, *FAULTS])
def test_dirty_controls(fault, tmp_path):
    with sqlite3.connect(":memory:") as c:
        for name, ddl in ENTITIES.items():
            # Raw staging accepts malformed types, duplicates and null identifiers.
            cols = [s.split()[0] for s in ddl.split(", ")]
            c.execute(f"CREATE TABLE {name} ({','.join(cols)})")
            c.executemany(
                f"INSERT INTO {name} VALUES ({','.join('?' for _ in cols)})",
                (tuple(r.values()) for r in injected(name, 20, 7, fault)),
            )
        results = evaluate(SqliteQueries(c), CONFIG, tmp_path)
    failed = {r.rule_id for r in results if r.status == "FAIL"}
    if fault:
        assert TARGET[fault] in failed
    else:
        assert not failed
    assert all(len(r.sampled_mismatches) <= 5 and Path(r.evidence_path).is_file() for r in results)


def test_bounded_samples(tmp_path):
    with sqlite3.connect(":memory:") as c:
        c.execute("create table orders(id)")
        c.executemany("insert into orders values (?)", [(i,) for i in range(50)])
        recipe = tmp_path / "rule.yml"
        recipe.write_text(
            "rules:\n- {id: all_bad, name: all rows, dataset: orders, sql: 'select id from orders'}"
        )
        result = evaluate(SqliteQueries(c), recipe, tmp_path)[0]
        assert result.mismatch_count == 50 and len(result.sampled_mismatches) == 5
