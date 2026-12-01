"""Executed in the Spark driver image with the same Python as both workers."""

import json
import os
from pathlib import Path
import socket
import sys
import time
from uuid import uuid4

from pyspark import TaskContext
from pyspark.sql import SparkSession


def wait_for(path: Path, seconds: float = 180) -> None:
    deadline = time.monotonic() + seconds
    while not path.exists():
        if time.monotonic() >= deadline:
            raise TimeoutError(str(path))
        time.sleep(0.1)


def main() -> None:
    directory = Path(sys.argv[1])
    case = sys.argv[2]
    prefix = "spark.sql.catalog.lab."
    settings = {
        "spark.sql.catalog.lab": "org.apache.iceberg.spark.SparkCatalog",
        "spark.sql.extensions": "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
        prefix + "type": "jdbc",
        prefix
        + "uri": f"jdbc:mysql://mysql:{os.environ['MYSQL_PORT']}/lab?sslMode=DISABLED&allowPublicKeyRetrieval=true",
        prefix + "jdbc.user": "lab",
        prefix + "jdbc.password": os.environ["MYSQL_PASSWORD"],
        prefix + "jdbc.schema-version": "V1",
        prefix + "warehouse": "s3://warehouse/lab",
        prefix + "io-impl": "org.apache.iceberg.aws.s3.S3FileIO",
        prefix + "s3.endpoint": f"http://minio:{os.environ['MINIO_PORT']}",
        prefix + "s3.path-style-access": "true",
        prefix + "client.region": "us-east-1",
        prefix + "s3.access-key-id": "labadmin",
        prefix + "s3.secret-access-key": os.environ["MINIO_SECRET_KEY"],
        "spark.sql.session.timeZone": "UTC",
        "spark.sql.shuffle.partitions": "4",
    }
    builder = SparkSession.builder.appName("lql-distributed-" + case)
    for key, value in settings.items():
        builder = builder.config(key, value)
    s = builder.getOrCreate()
    sc = s.sparkContext
    sc.setLogLevel("WARN")
    assert sc.master == "spark://spark-master:7077"
    n = 20000
    expected = n * (n - 1) // 2
    try:
        if case in ("shuffle", "shuffle-fetch"):

            def map_rows(rows):
                host = socket.gethostname()
                ctx = TaskContext.get()
                assert ctx is not None
                (directory / f"map-{host}-{ctx.partitionId()}-{ctx.taskAttemptId()}").write_text(
                    os.environ["SPARK_LOCAL_DIRS"]
                )
                return ((value % 2, value) for value in rows)

            shuffle = sc.parallelize(range(n), 2).mapPartitions(map_rows).partitionBy(2)
            before = shuffle.values().sum()
            assert before == expected
            (directory / "shuffle-ready").touch()
            wait_for(directory / "release")
            after = shuffle.values().sum()
            assert after == before
            details = {
                "before": before,
                "after": after,
                "maps": sorted(p.name for p in directory.glob("map-*")),
            }
        else:

            def gated(rows):
                host = socket.gethostname()
                ctx = TaskContext.get()
                assert ctx is not None
                partition = ctx.partitionId()
                attempt = ctx.attemptNumber()
                (directory / f"task-{host}-{partition}-{attempt}").touch()
                wait_for(directory / "release")
                values = list(rows)
                yield (partition, attempt, host, len(values), sum(values))

            results = sc.parallelize(range(n), 2).mapPartitions(gated).collect()
            assert sum(r[3] for r in results) == n
            assert sum(r[4] for r in results) == expected
            assert len({r[0] for r in results}) == 2
            assert max(r[1] for r in results) > 0, results
            details = {"tasks": results}
        # Use the distributed scheduler for an actual durable Iceberg write and read.
        ns = "dist_" + uuid4().hex[:12]
        table = f"lab.{ns}.orders"
        s.sql(f"CREATE NAMESPACE lab.{ns}")
        try:
            s.sql(f"CREATE TABLE {table} USING iceberg AS SELECT id,id%20 bucket FROM range({n})")
            actual = s.sql(
                f"SELECT count(*) n,sum(id) total,count(DISTINCT id) keys FROM {table}"
            ).first()
            assert actual is not None
            assert tuple(actual) == (n, expected, n)
            details.update(
                rows=actual.asDict(), master=sc.master, application_id=sc.applicationId, case=case
            )
        finally:
            s.sql(f"DROP TABLE IF EXISTS {table} PURGE")
            s.sql(f"DROP NAMESPACE lab.{ns}")
        (directory / "result.json").write_text(json.dumps(details, indent=2))
    finally:
        sc.stop()
        # Spark creates event logs with owner-only permissions. The log directory
        # belongs to this synthetic run and must be readable by host CI.
        for path in (directory / "events").rglob("*"):
            if path.is_file():
                path.chmod(0o644)
            elif path.is_dir():
                path.chmod(0o755)


if __name__ == "__main__":
    main()
