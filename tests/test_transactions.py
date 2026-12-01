from uuid import uuid4
import pytest
from lakehouse_lab.iceberg import inspect
from lakehouse_lab.runtime import evidence

pytestmark = [pytest.mark.integration, pytest.mark.iceberg]


def test_staged_overwrite_conflict(spark, iceberg_table):
    from py4j.protocol import Py4JJavaError

    t = iceberg_table
    spark.sql(
        f"CREATE TABLE {t} (id BIGINT,amount INT) USING iceberg TBLPROPERTIES ('format-version'='2')"
    )
    spark.sql(f"INSERT INTO {t} VALUES (1,100)")
    jvm = spark._jvm
    table = jvm.org.apache.iceberg.spark.Spark3Util.loadIcebergTable(spark._jsparkSession, t)
    snapshot = table.currentSnapshot().snapshotId()
    tasks = table.newScan().planFiles()
    try:
        datafile = tasks.iterator().next().file().copy()
    finally:
        tasks.close()
    txn = table.newTransaction()
    overwrite = txn.newOverwrite().deleteFile(datafile).validateFromSnapshot(snapshot)
    overwrite.validateNoConflictingData().validateNoConflictingDeletes().commit()

    def current():
        spark.sql(f"REFRESH TABLE {t}")
        return spark.sql(f"SELECT amount FROM {t} WHERE id=1").first()[0]

    assert current() == 100
    spark.sql(f"UPDATE {t} SET amount=101 WHERE id=1")
    with pytest.raises(Py4JJavaError) as error:
        txn.commitTransaction()
    assert "ValidationException" in str(error.value.java_exception)
    assert current() == 101
    assert spark.sql(f"SELECT amount FROM {t} VERSION AS OF {snapshot}").first()[0] == 100
    evidence(
        "conflict-" + uuid4().hex,
        {
            "staged_visible": False,
            "error": str(error.value.java_exception),
            "after": inspect(spark, t),
        },
    )


def test_unpublished_data_file(spark, iceberg_table):
    from pathlib import Path
    import os
    import shutil
    import time
    from urllib.parse import urlsplit, unquote
    from minio.commonconfig import CopySource
    from lakehouse_lab.runtime import storage

    t = iceberg_table
    spark.sql(f"CREATE TABLE {t}(id BIGINT) USING iceberg")
    spark.sql(f"INSERT INTO {t} VALUES (1)")
    before = inspect(spark, t)
    original = before["files"]["sample"][0]["file_path"]
    uri = urlsplit(original)
    orphan = original.rsplit("/", 1)[0] + "/uncommitted-" + uuid4().hex + ".parquet"
    dest = urlsplit(orphan)
    # Stage a second real Parquet object without publishing its manifest.
    if uri.scheme == "s3":
        client = storage()
        client.copy_object(
            uri.netloc, dest.path.lstrip("/"), CopySource(uri.netloc, uri.path.lstrip("/"))
        )
    else:
        path = Path(unquote(dest.path))
        shutil.copyfile(Path(unquote(uri.path)), path)
        old = time.time() - 7 * 86400
        os.utime(path, (old, old))
    try:
        assert spark.sql(f"SELECT count(*) FROM {t}").first()[0] == 1
        after = inspect(spark, t)
        assert before["current_snapshot"] == after["current_snapshot"]
        assert all(r["file_path"] != orphan for r in after["files"]["sample"])
        mode = "staged S3 object"
        if uri.scheme != "s3":
            # Actual file mtime is older than the normal retention interval.
            results = spark.sql(
                f"CALL lab.system.remove_orphan_files(table=>'{t[4:]}',dry_run=>true)"
            ).collect()
            assert any("uncommitted-" in str(r) for r in results)
            spark.sql(f"CALL lab.system.remove_orphan_files(table=>'{t[4:]}')")
            assert not path.exists()
            assert spark.sql(f"SELECT count(*) FROM {t}").first()[0] == 1
            mode = "filesystem retention discovery and cleanup"
        evidence(
            "orphan-" + uuid4().hex,
            {
                "scenario": mode,
                "staged_object": orphan,
                "before": before["current_snapshot"],
                "after": after["current_snapshot"],
                "visible_rows": 1,
            },
        )
    finally:
        if uri.scheme == "s3":
            client.remove_object(uri.netloc, dest.path.lstrip("/"))
        else:
            path.unlink(missing_ok=True)
