import os
from uuid import uuid4
import pytest
from lakehouse_lab.dataset import golden
from lakehouse_lab.runtime import db, storage, evidence
from lakehouse_lab.iceberg import inspect
from lakehouse_lab.pipeline import replay

pytestmark = [pytest.mark.e2e]


def totals(s):
    return (
        s.sql(
            "SELECT count(*) orders,sum(amount_cents) gross_cents,sum(paid_cents) paid_cents FROM lab.dwd.orders"
        )
        .first()
        .asDict()
    )


def boundary():
    with db() as c, c.cursor() as q:
        q.execute("SELECT seq FROM checkpoint WHERE id=1")
        return q.fetchone()[0]


@pytest.mark.smoke
def test_persisted_business_path(spark):
    assert os.environ.get("LAB_BACKEND") == "mysql-minio"
    n, seed = int(os.environ["LAB_SIZE"]), int(os.environ["LAB_SEED"])
    expected = golden(n, seed)
    # Immutable source layer can be tested again after a replay.
    actual = (
        spark.sql(
            "SELECT count(*) orders,sum(amount_cents) gross_cents,sum(CASE WHEN status='paid' THEN amount_cents ELSE 0 END) paid_cents FROM lab.ods.orders"
        )
        .first()
        .asDict()
    )
    with db() as c, c.cursor() as q:
        q.execute("SELECT count(*),sum(amount_cents) FROM orders")
        source = q.fetchone()
    assert source == (expected["orders"], expected["gross_cents"])
    assert actual == expected
    if boundary() == 0:
        assert totals(spark) == expected
        from pathlib import Path
        from lakehouse_lab.quality import SparkQueries, evaluate, hash_reconciliation

        results = evaluate(
            SparkQueries(spark), Path("config/lakehouse-rules.yml"), Path("artifacts/quality")
        )
        assert all(r.status == "PASS" for r in results), [(r.rule_id, r.actual) for r in results]
        query = hash_reconciliation(
            "lab.ods.orders",
            "lab.dwd.orders",
            {"id": "long", "amount_cents": "long", "status": "string"},
        )
        assert not spark.sql(query).take(1)
    current = totals(spark)
    assert spark.sql("SELECT orders,paid_cents FROM lab.ads.operations").first().asDict() == {
        k: current[k] for k in ("orders", "paid_cents")
    }
    meta = inspect(spark, "lab.ods.orders")
    file = meta["files"]["sample"][0]["file_path"].removeprefix("s3://warehouse/")
    assert storage().stat_object("warehouse", file).size > 0
    evidence(
        "business-smoke",
        {
            "run_id": str(uuid4()),
            "backend": "mysql-minio",
            "expected": expected,
            "actual": actual,
            "source": source,
            "metadata": meta,
        },
    )


@pytest.mark.chaos
def test_replay_recovery(spark):
    """Uses isolated control and catalog state as prepared by the integration runner."""
    assert os.environ.get("LAB_BACKEND") == "mysql-minio"
    n = int(os.environ["LAB_SIZE"])
    # The run may resume from a previous integration run.
    if boundary() == 0:
        original = totals(spark)
        with pytest.raises(ConnectionError):
            replay(spark, 4, fail_after_commit=True)
        assert boundary() == 0
        replay(spark, 4)
        assert totals(spark)["orders"] == n - 1
        evidence(
            "recovery", {"before": original, "after_delete": totals(spark), "watermark": boundary()}
        )
    replay(spark, 6)
    final = totals(spark)
    assert final["orders"] == n + 1
    assert [
        tuple(r)
        for r in spark.sql(
            f"SELECT id,amount_cents FROM lab.dwd.orders WHERE id IN (1,{n + 1}) ORDER BY id"
        ).collect()
    ] == [(1, 904), (n + 1, 901)]
    replay(spark, 6)
    assert boundary() == 6
    assert totals(spark) == final
