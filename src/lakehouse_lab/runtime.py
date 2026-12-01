import json
import os
import re
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator
from uuid import uuid4

import pymysql
from minio import Minio
from urllib3 import PoolManager, Retry, Timeout

from .dataset import ENTITIES, records

ROOT = Path(__file__).resolve().parents[2]


def evidence(name: str, payload: Any) -> Path:
    directory = Path(os.getenv("LAB_ARTIFACTS", "artifacts"))
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.json"
    tmp = path.with_suffix(f".{uuid4().hex}.tmp")
    tmp.write_text(json.dumps(payload, indent=2, default=str, ensure_ascii=False) + "\n")
    tmp.replace(path)
    return path


def db() -> pymysql.Connection:
    return pymysql.connect(
        host=os.environ["MYSQL_HOST"],
        port=int(os.environ["MYSQL_PORT"]),
        user="lab",
        password=os.environ["MYSQL_PASSWORD"],
        database="lab",
        connect_timeout=10,
        read_timeout=600,
        write_timeout=60,
        autocommit=False,
    )


@contextmanager
def writer_lock() -> Iterator[pymysql.Connection]:
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT GET_LOCK('lakehouse_lab_writer',30)")
        if cur.fetchone() != (1,):
            raise TimeoutError("lab writer lock")
        try:
            yield conn
        except BaseException:
            conn.rollback()
            raise
        finally:
            cur.execute("SELECT RELEASE_LOCK('lakehouse_lab_writer')")


def storage() -> Minio:
    return Minio(
        os.environ["MINIO_ENDPOINT"],
        access_key="labadmin",
        secret_key=os.environ["MINIO_SECRET_KEY"],
        secure=False,
        region="us-east-1",
        http_client=PoolManager(timeout=Timeout(connect=5, read=60), retries=Retry(total=2)),
    )


def seed(size: int, seed_value: int) -> None:
    obj = storage()
    if not obj.bucket_exists("warehouse"):
        obj.make_bucket("warehouse")
    seed_mysql(size, seed_value)


def seed_mysql(size: int, seed_value: int) -> None:
    with writer_lock() as conn, conn.cursor() as cur:
        for name, ddl in ENTITIES.items():
            cur.execute(f"CREATE TABLE IF NOT EXISTS {name} ({ddl}) ENGINE=InnoDB")
        cur.execute(
            "CREATE TABLE IF NOT EXISTS seed_config (id INT PRIMARY KEY, n BIGINT, seed BIGINT)"
        )
        cur.execute("CREATE TABLE IF NOT EXISTS checkpoint (id INT PRIMARY KEY, seq BIGINT)")
        cur.execute("SELECT n,seed FROM seed_config WHERE id=1")
        old = cur.fetchone()
        if old:
            if old != (size, seed_value):
                raise ValueError("Existing seed differs. Use a fresh project volume set.")
            return
        for name in ENTITIES:
            batch = []
            columns = [c.split()[0] for c in ENTITIES[name].split(", ")]
            sql = f"INSERT INTO {name} ({','.join(columns)}) VALUES ({','.join('%s' for _ in columns)})"
            for item in records(name, size, seed_value):
                batch.append(tuple(item[c] for c in columns))
                if len(batch) == 1000:
                    cur.executemany(sql, batch)
                    batch.clear()
            if batch:
                cur.executemany(sql, batch)
        cur.execute("INSERT INTO seed_config VALUES(1,%s,%s)", (size, seed_value))
        conn.commit()


def spark_session(local_warehouse: Path | None = None) -> Any:
    from pyspark.sql import SparkSession

    jar_dir = Path(os.getenv("LAB_JARS", str(ROOT / ".cache/jars")))
    jars = [
        jar_dir / r["url"].rsplit("/", 1)[-1]
        for r in json.loads((ROOT / "config/jars.json").read_text())
    ]
    if not all(p.is_file() for p in jars):
        raise RuntimeError("Run make bootstrap to install pinned JVM jars")
    conf = {
        "spark.jars": ",".join(map(str, jars)),
        "spark.sql.extensions": "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
        "spark.sql.catalog.lab": "org.apache.iceberg.spark.SparkCatalog",
        "spark.sql.session.timeZone": "UTC",
        "spark.sql.shuffle.partitions": "2",
        "spark.sql.adaptive.enabled": "true",
        "spark.ui.enabled": "false",
        "spark.driver.memory": "1g",
        "spark.driver.extraJavaOptions": "-XX:ActiveProcessorCount=2",
        "spark.redaction.regex": "(?i)secret|password|token|access[.]?key",
    }
    if event_dir := os.getenv("LAB_EVENT_LOG_DIR"):
        directory = Path(event_dir).resolve()
        directory.mkdir(parents=True, exist_ok=True)
        conf.update(
            {
                "spark.eventLog.enabled": "true",
                "spark.eventLog.dir": directory.as_uri(),
                "spark.eventLog.compress": "false",
                "spark.eventLog.rolling.enabled": "false",
            }
        )
    prefix = "spark.sql.catalog.lab."
    if local_warehouse:
        conf.update(
            {prefix + "type": "hadoop", prefix + "warehouse": local_warehouse.resolve().as_uri()}
        )
    else:
        conf.update(
            {
                prefix + "type": "jdbc",
                prefix + "uri": jdbc_url(),
                prefix + "jdbc.user": "lab",
                prefix + "jdbc.password": os.environ["MYSQL_PASSWORD"],
                prefix + "warehouse": "s3://warehouse/lab",
                prefix + "jdbc.schema-version": "V1",
                prefix + "io-impl": "org.apache.iceberg.aws.s3.S3FileIO",
                prefix + "s3.endpoint": "http://" + os.environ["MINIO_ENDPOINT"],
                prefix + "s3.path-style-access": "true",
                prefix + "client.region": "us-east-1",
                prefix + "s3.access-key-id": "labadmin",
                prefix + "s3.secret-access-key": os.environ["MINIO_SECRET_KEY"],
            }
        )
    builder = SparkSession.builder.master("local[2]").appName(
        "Lakehouse Quality Lab / " + os.getenv("LAB_RUN_LABEL", "local")
    )
    for k, v in conf.items():
        builder = builder.config(k, v)
    return builder.getOrCreate()


def jdbc_url() -> str:
    return f"jdbc:mysql://{os.environ['MYSQL_HOST']}:{int(os.environ['MYSQL_PORT'])}/lab?sslMode=DISABLED&allowPublicKeyRetrieval=true&connectionTimeZone=UTC&connectTimeout=10000&socketTimeout=120000"


def jdbc_table(spark: Any, name: str) -> Any:
    if name not in ENTITIES and name != "live_cdc_events":
        raise ValueError(name)
    from pyspark.sql import functions as F

    source = spark.read.jdbc(
        jdbc_url(),
        name,
        properties={
            "user": "lab",
            "password": os.environ["MYSQL_PASSWORD"],
            "driver": "com.mysql.cj.jdbc.Driver",
            "fetchsize": "1000",
            "useCursorFetch": "true",
        },
    )

    # Project MySQL bounded string columns to unbounded Iceberg STRING.
    # concat preserves NULL, trailing spaces and Unicode, while removing JDBC's
    # source-only __CHAR_VARCHAR_TYPE_STRING metadata from the projected field.
    return source.select(
        *[
            F.concat(F.col(f.name), F.lit("")).alias(f.name)
            if "__CHAR_VARCHAR_TYPE_STRING" in f.metadata
            else F.col(f.name)
            for f in source.schema.fields
        ]
    )


def safe_table(name: str) -> str:
    if not re.fullmatch(r"lab\.[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*", name):
        raise ValueError("Expected a lab.namespace.table identifier")
    return name
