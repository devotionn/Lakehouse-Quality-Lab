"""Doris compares against stable, writer-owned Iceberg tables."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import os
import time
from decimal import Decimal
from uuid import uuid4

import pymysql
import pytest

from lakehouse_lab.runtime import evidence

pytestmark = [pytest.mark.integration, pytest.mark.compatibility]


@contextmanager
def connect():
    with pymysql.connect(
        host="127.0.0.1",
        port=19030,
        user="root",
        connect_timeout=5,
        read_timeout=60,
        write_timeout=10,
        autocommit=True,
    ) as db:
        with db.cursor() as cursor:
            cursor.execute("SET time_zone = '+00:00'")
            yield cursor


def fetch(sql):
    with connect() as c:
        c.execute(sql)
        return list(c.fetchall())


def normalize(rows):
    # DB drivers can return DATE as a date or string and DECIMAL as Decimal.
    return [[str(x) if x is not None else None for x in row] for row in rows]


@pytest.fixture(scope="module")
def catalog():
    props = {
        "type": "iceberg",
        "iceberg.catalog.type": "jdbc",
        "iceberg.jdbc.catalog_name": "lab",
        "iceberg.jdbc.uri": "jdbc:mysql://mysql:3306/lab?sslMode=DISABLED&allowPublicKeyRetrieval=true",
        "iceberg.jdbc.user": "lab",
        "iceberg.jdbc.password": os.environ["MYSQL_PASSWORD"],
        "iceberg.jdbc.init-catalog-tables": "false",
        "iceberg.jdbc.schema-version": "V1",
        "iceberg.jdbc.driver_class": "com.mysql.cj.jdbc.Driver",
        "iceberg.jdbc.driver_url": "mysql-connector-j-9.4.0.jar",
        "warehouse": "s3://warehouse/lab",
        "s3.endpoint": "http://minio:9000",
        "s3.region": "us-east-1",
        "s3.access_key": "labadmin",
        "s3.secret_key": os.environ["MINIO_SECRET_KEY"],
        "use_path_style": "true",
    }
    # Generated catalog name and trusted local configuration only.
    catalog = "audit_" + uuid4().hex[:10]
    sql = "CREATE CATALOG " + catalog + " PROPERTIES (" + ",".join("%s=%s" for _ in props) + ")"
    with connect() as c:
        try:
            c.execute(sql, tuple(v for pair in props.items() for v in pair))
        except pymysql.MySQLError as exc:
            message = str(exc)
            for secret in ("MYSQL_PASSWORD", "MINIO_SECRET_KEY"):
                message = message.replace(os.environ[secret], "[redacted]")
            raise RuntimeError(message) from None
    try:
        yield catalog
    finally:
        fetch(f"DROP CATALOG IF EXISTS {catalog}")


def test_published_orders_and_concurrency(spark, catalog):
    sql = "SELECT count(*),sum(amount_cents),count(DISTINCT id) FROM {}.ods.orders"
    expected = list(map(tuple, spark.sql(sql.format("lab")).collect()))
    with ThreadPoolExecutor(3) as pool:
        actual = list(pool.map(lambda _: fetch(sql.format(catalog)), range(3)))
    assert actual == [expected] * 3
    # Read each deterministic order, not just its total.
    query = "SELECT id,trip_id,amount_cents,status FROM {}.ods.orders ORDER BY id"
    rows = fetch(query.format(catalog))
    assert normalize(rows) == normalize(spark.sql(query.format("lab")).collect())
    evidence(
        "doris-orders",
        {
            "spark": expected,
            "doris": actual,
            "field_rows_compared": len(rows),
            "stable_publication": True,
            "concurrent_sessions": 3,
        },
    )


def test_schema_types_and_refresh(spark, catalog, iceberg_table):
    table = iceberg_table
    foreign = table.replace("lab.", catalog + ".", 1)
    spark.sql(f"""CREATE TABLE {table}(id BIGINT,amount DECIMAL(12,4),note STRING,day DATE,stamp TIMESTAMP)
      USING iceberg TBLPROPERTIES ('format-version'='2')""")
    spark.sql(f"""INSERT INTO {table} VALUES
      (1,12.3456,NULL,DATE '2025-01-02',TIMESTAMP '2025-01-02T01:00:00+01:00'),
      (2,-0.0100,'x',DATE '2024-02-29',TIMESTAMP '2024-02-29T23:10:00Z')""")
    # Use epoch seconds to compare timestamp semantics across driver timezone handling.
    spark_query = f"SELECT id,amount,note,day,unix_timestamp(stamp) FROM {table} ORDER BY id"
    doris_query = f"SELECT id,amount,note,day,unix_timestamp(stamp) FROM {foreign} ORDER BY id"
    expected = normalize(spark.sql(spark_query).collect())
    fetch(f"REFRESH CATALOG {catalog}")
    actual = normalize(fetch(doris_query))
    # Doris returns epoch seconds as DECIMAL(?,6); Spark returns BIGINT.
    # Compare the numeric value without discarding fractional differences.
    assert [r[:4] for r in actual] == [r[:4] for r in expected]
    assert [Decimal(r[4]) for r in actual] == [Decimal(r[4]) for r in expected]
    assert Decimal(actual[0][1]) == Decimal("12.3456") and actual[0][2] is None
    spark.sql(f"ALTER TABLE {table} ADD COLUMNS (memo STRING)")
    spark.sql(
        f"INSERT INTO {table} (id,amount,note,day,stamp,memo) VALUES(3,1.0000,NULL,NULL,NULL,'new')"
    )
    fetch(f"REFRESH TABLE {foreign}")
    evolved = fetch(f"SELECT id,memo FROM {foreign} ORDER BY id")
    assert evolved == [(1, None), (2, None), (3, "new")]
    evidence("doris-types", {"spark": expected, "doris": actual, "after_schema_evolution": evolved})


def test_query_timeout(catalog):
    start = time.monotonic()
    with connect() as c:
        c.execute("SET query_timeout=1")
        with pytest.raises(pymysql.MySQLError) as exc:
            c.execute('SELECT sum(sin(number)) FROM numbers("number"="1000000000")')
        elapsed = time.monotonic() - start
        message = str(exc.value).lower()
        assert "timeout" in message or "time out" in message, message
        assert elapsed < 45
        c.execute("SELECT 1")
        assert c.fetchone() == (1,)
    evidence(
        "doris-timeout", {"elapsed_seconds": elapsed, "error": message, "connection_reusable": True}
    )
