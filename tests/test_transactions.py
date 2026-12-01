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
