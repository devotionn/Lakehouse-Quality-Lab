import os
from uuid import uuid4
import pytest
from lakehouse_lab.dataset import golden
from lakehouse_lab.runtime import db, storage, evidence
from lakehouse_lab.iceberg import inspect
from lakehouse_lab.pipeline import replay, namespace, initialize_models
from lakehouse_lab.publication import capture, store_manifest, read_manifest, pinned_table

pytestmark = [pytest.mark.e2e]


def totals(s, slot=1):
    return (
        s.sql(
            f"SELECT count(*) orders,sum(amount_cents) gross_cents,sum(paid_cents) paid_cents FROM {namespace('dwd', slot)}.orders"
        )
        .first()
        .asDict()
    )


def boundary(slot=1):
    with db() as c, c.cursor() as q:
        q.execute("SELECT seq FROM checkpoint WHERE id=%s", (slot,))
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


@pytest.fixture
def publication(spark):
    slot = 3 + uuid4().int % (2**31 - 4)
    with db() as c, c.cursor() as q:
        q.execute("INSERT INTO checkpoint VALUES (%s,0)", (slot,))
        c.commit()
    try:
        initialize_models(spark, slot)
        with db() as c, c.cursor() as q:
            store_manifest(q, capture(spark, slot, 0))
            c.commit()
        yield slot
    finally:
        for layer in ("ads", "dws", "dwd"):
            ns = namespace(layer, slot)
            if spark.catalog.databaseExists(ns):
                for table in spark.sql(f"SHOW TABLES IN {ns}").collect():
                    spark.sql(f"DROP TABLE {ns}.{table.tableName} PURGE")
                spark.sql(f"DROP NAMESPACE {ns}")
        with db() as c, c.cursor() as q:
            q.execute("DELETE FROM publication_manifests WHERE slot=%s", (slot,))
            q.execute("DELETE FROM checkpoint WHERE id=%s", (slot,))
            c.commit()


@pytest.mark.chaos
@pytest.mark.parametrize("fault", ["fail_after_commit", "before_checkpoint"])
def test_replay_recovery(spark, publication, fault):
    assert os.environ.get("LAB_BACKEND") == "mysql-minio"
    slot = publication
    n = int(os.environ["LAB_SIZE"])
    before = totals(spark, slot)
    old_manifest = read_manifest(slot)

    def published(m):
        table = pinned_table(m, namespace("ads", slot) + ".operations")
        return spark.sql(f"SELECT orders,paid_cents FROM {table}").first().asDict()

    assert published(old_manifest) == {k: before[k] for k in ("orders", "paid_cents")}
    with pytest.raises(ConnectionError):
        replay(spark, 4, slot=slot, **{fault: True})
    assert boundary(slot) == 0
    assert read_manifest(slot) == old_manifest
    assert published(old_manifest) == {k: before[k] for k in ("orders", "paid_cents")}
    replay(spark, 4, slot=slot)
    deleted = totals(spark, slot)
    assert deleted["orders"] == n - 1
    replay(spark, 6, slot=slot)
    final = totals(spark, slot)
    assert final["orders"] == n + 1
    table = namespace("dwd", slot) + ".orders"
    assert [
        tuple(r)
        for r in spark.sql(
            f"SELECT id,amount_cents FROM {table} WHERE id IN (1,{n + 1}) ORDER BY id"
        ).collect()
    ] == [(1, 904), (n + 1, 901)]
    replay(spark, 6, slot=slot)
    assert boundary(slot) == 6 and totals(spark, slot) == final
    assert published(read_manifest(slot)) == {k: final[k] for k in ("orders", "paid_cents")}
    assert published(read_manifest(slot, 0)) == {k: before[k] for k in ("orders", "paid_cents")}
    evidence(
        "recovery-" + fault,
        {
            "before": before,
            "after_delete": deleted,
            "final": final,
            "watermark": boundary(slot),
            "old_manifest": old_manifest,
            "new_manifest": read_manifest(slot),
        },
    )
