"""Tests for preconditions where accepting invalid data could mutate the lake."""

import sqlite3
import pytest
from lakehouse_lab.benchmark import percentile
from lakehouse_lab.dataset import golden, records
from lakehouse_lab.pipeline import replay, namespace
from lakehouse_lab.quality import SqliteQueries, evaluate, hash_reconciliation, spark_digest

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("size,seed", [(0, 7), (-1, 7), (5, -1)])
def test_bad_population(size, seed):
    with pytest.raises(ValueError):
        golden(size, seed)
    with pytest.raises(ValueError):
        list(records("orders", size, seed))


def test_replay_rejects_bad_window_before_io():
    for args in (
        {"high": 0},
        {"high": 1, "retries": 0},
        {"high": 1, "feed": "unknown"},
        {"high": 1, "slot": 2},
        {"high": 1, "slot": 1, "feed": "live_cdc_events"},
    ):
        with pytest.raises(ValueError):
            replay(None, **args)
    with pytest.raises(ValueError):
        namespace("raw", 1)


def test_invalid_rule_is_error_not_pass(tmp_path):
    config = tmp_path / "rules.yml"
    config.write_text(
        "rules:\n- {id: missing, name: missing source, dataset: orders, sql: 'SELECT id FROM absent'}"
    )
    with sqlite3.connect(":memory:") as conn:
        result = evaluate(SqliteQueries(conn), config, tmp_path)[0]
    assert result.status == "ERROR" and result.mismatch_count is None


def test_digest_and_percentile_boundaries():
    with pytest.raises(ValueError):
        spark_digest({})
    with pytest.raises(ValueError):
        spark_digest({"name": "unknown_type"})
    with pytest.raises(ValueError):
        hash_reconciliation("lab.ods.orders", "lab.dwd.orders", {"id": "long"}, 0)
    assert percentile([1.0, 3.0, 2.0], 0.5) == 2.0
    assert percentile([1.0, 3.0, 2.0], 0.99) == 3.0
    with pytest.raises(ValueError):
        percentile([], 0.99)
