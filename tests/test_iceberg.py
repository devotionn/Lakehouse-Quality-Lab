from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from uuid import uuid4
import pytest
from lakehouse_lab.iceberg import inspect
from lakehouse_lab.runtime import evidence

pytestmark = [pytest.mark.iceberg, pytest.mark.integration]


def snap(s, t):
    return s.sql(
        f"SELECT snapshot_id FROM {t}.history ORDER BY made_current_at DESC LIMIT 1"
    ).first()[0]


def rows(s, t):
    return [tuple(r) for r in s.sql(f"SELECT id,amount FROM {t} ORDER BY id").take(20)]


def create(s, t, mode="copy-on-write"):
    s.sql(f"""CREATE TABLE {t} (id BIGINT,amount INT) USING iceberg
      TBLPROPERTIES ('format-version'='2','write.delete.mode'='{mode}','write.update.mode'='{mode}')""")


def test_history_and_rollback(spark, iceberg_table):
    t = iceberg_table
    create(spark, t)
    spark.sql(f"INSERT INTO {t} VALUES (1,100),(2,200)")
    first = snap(spark, t)
    spark.sql(f"UPDATE {t} SET amount=101 WHERE id=1")
    assert rows(spark, t) == [(1, 101), (2, 200)]
    spark.sql(f"DELETE FROM {t} WHERE id=2")
    assert rows(spark, t) == [(1, 101)]
    assert rows(spark, f"{t} VERSION AS OF {first}") == [(1, 100), (2, 200)]
    before = inspect(spark, t)
    assert len(before["snapshots"]["sample"]) == 3
    assert before["manifests"]["sample"] and before["files"]["sample"]
    spark.sql(f"CALL lab.system.rollback_to_snapshot('{t[4:]}',{first})")
    assert rows(spark, t) == [(1, 100), (2, 200)]
    evidence(
        "history-" + uuid4().hex,
        {"before_rollback": before, "after": inspect(spark, t), "rows": rows(spark, t)},
    )


def test_schema_partition_evolution(spark, iceberg_table):
    from pyspark.errors import AnalysisException

    t = iceberg_table
    create(spark, t)
    spark.sql(f"ALTER TABLE {t} ADD PARTITION FIELD bucket(2,id)")
    spark.sql(f"INSERT INTO {t} VALUES (1,100)")
    spark.sql(f"ALTER TABLE {t} ADD COLUMNS (memo STRING)")
    spark.sql(f"ALTER TABLE {t} RENAME COLUMN memo TO note")
    spark.sql(f"ALTER TABLE {t} ALTER COLUMN amount TYPE BIGINT")
    spark.sql(f"ALTER TABLE {t} ALTER COLUMN note AFTER id")
    spark.sql(f"ALTER TABLE {t} REPLACE PARTITION FIELD bucket(2,id) WITH bucket(4,id)")
    spark.sql(f"INSERT INTO {t} (id,amount,note) VALUES (2,200,'new')")
    assert [tuple(r) for r in spark.sql(f"SELECT id,note FROM {t} ORDER BY id").collect()] == [
        (1, None),
        (2, "new"),
    ]
    assert spark.sql(f"SELECT count(*) FROM {t} WHERE id=2").first()[0] == 1
    with pytest.raises(AnalysisException):
        spark.sql(f"ALTER TABLE {t} ALTER COLUMN amount TYPE BOOLEAN")
    spark.sql(f"ALTER TABLE {t} DROP COLUMN note")
    meta = inspect(spark, t)
    assert len({f["spec_id"] for f in meta["files"]["sample"]}) == 2
    assert rows(spark, t) == [(1, 100), (2, 200)]
    evidence("evolution-" + uuid4().hex, meta)


def test_compaction_and_expiration(spark, iceberg_table):
    t = iceberg_table
    create(spark, t)
    for k in range(3):
        spark.sql(f"INSERT INTO {t} VALUES ({k},100)")
    old = snap(spark, t)
    expected = rows(spark, t)
    before = inspect(spark, t)
    result = spark.sql(
        f"""CALL lab.system.rewrite_data_files(table=>'{t[4:]}',options=>map('min-input-files','2','rewrite-all','true'))"""
    ).first()
    assert result.rewritten_data_files_count >= 2
    assert rows(spark, t) == expected
    stamp = (datetime.now(timezone.utc) + timedelta(seconds=1)).strftime("%Y-%m-%d %H:%M:%S")
    spark.sql(
        f"CALL lab.system.expire_snapshots(table=>'{t[4:]}',older_than=>TIMESTAMP '{stamp}',retain_last=>1)"
    )
    assert rows(spark, t) == expected
    assert spark.sql(f"SELECT count(*) FROM {t}.snapshots WHERE snapshot_id={old}").first()[0] == 0
    evidence(
        "compaction-" + uuid4().hex,
        {
            "before": before,
            "after": inspect(spark, t),
            "rows": expected,
            "rewrite": result.asDict(),
        },
    )


def test_mor_delete_files(spark, iceberg_table):
    t = iceberg_table
    create(spark, t, "merge-on-read")
    # Co-locate rows so a selective delete cannot drop an entire data file.
    spark.sql(f"INSERT INTO {t} SELECT /*+ COALESCE(1) */ id,CAST(id AS INT) FROM range(10)")
    spark.sql(f"DELETE FROM {t} WHERE amount=3")
    meta = inspect(spark, t)
    assert any(f["content"] == 1 for f in meta["files"]["sample"])
    assert [i for i, _ in rows(spark, t)] == [0, 1, 2, 4, 5, 6, 7, 8, 9]
    evidence("delete-files-" + uuid4().hex, meta)


def test_concurrent_append(spark, iceberg_table):
    t = iceberg_table
    create(spark, t)

    def put(key):
        spark.newSession().sql(f"INSERT INTO {t} VALUES ({key}, {key})")

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(put, [1, 2]))
    spark.sql(f"REFRESH TABLE {t}")
    assert rows(spark, t) == [(1, 1), (2, 2)]
    evidence("concurrent-" + uuid4().hex, inspect(spark, t))


def test_planned_files_follow_partition_filter(spark, iceberg_table):
    t = iceberg_table
    spark.sql(
        f"CREATE TABLE {t} (id BIGINT,amount INT) USING iceberg PARTITIONED BY (bucket(8,id))"
    )
    spark.sql(f"INSERT INTO {t} SELECT id,cast(id as int) FROM range(128)")
    table = spark._jvm.org.apache.iceberg.spark.Spark3Util.loadIcebergTable(spark._jsparkSession, t)
    expr = spark._jvm.org.apache.iceberg.expressions.Expressions

    def count(scan):
        files = scan.planFiles()
        try:
            i = files.iterator()
            n = 0
            while i.hasNext():
                i.next()
                n += 1
            return n
        finally:
            files.close()

    full = count(table.newScan())
    selected = count(table.newScan().filter(expr.equal("id", 42)))
    assert 0 < selected < full
    assert spark.sql(f"SELECT amount FROM {t} WHERE id=42").first()[0] == 42
    evidence(
        "pruning-" + uuid4().hex,
        {
            "unfiltered_planned_files": full,
            "filtered_planned_files": selected,
            "predicate": "id = 42",
        },
    )


def test_normalized_hash_drilldown(spark, iceberg_table):
    from lakehouse_lab.quality import spark_digest

    fields = {"s": "string", "v": "decimal", "ts": "timestamp", "i": "long"}
    h = spark_digest(fields)
    assert h == spark_digest(dict(reversed(list(fields.items()))))

    def digest(s, v, ts, i):
        return spark.sql(
            f"SELECT {h} h FROM (SELECT {s} s,{v} v,TIMESTAMP '{ts}' ts,{i} i)"
        ).first()[0]

    x = digest("' xyz '", "1.20", "2025-01-01T01:00:00+01:00", "NULL")
    assert x == digest("'xyz'", "1.2000", "2025-01-01T00:00:00Z", "NULL")
    assert x != digest("'xyz'", "1.2001", "2025-01-01T00:00:00Z", "NULL")
    assert x != digest("'xyz'", "1.2000", "2025-01-01T00:00:00Z", "0")
