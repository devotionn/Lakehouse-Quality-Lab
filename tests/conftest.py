import os
from uuid import uuid4

import pytest
from lakehouse_lab.runtime import spark_session, evidence


@pytest.fixture(scope="session")
def spark(tmp_path_factory):
    mode = os.getenv("LAB_BACKEND", "files")
    if mode not in ("files", "mysql-minio"):
        pytest.fail(f"Unknown backend {mode}")
    root = tmp_path_factory.mktemp("warehouse") if mode == "files" else None
    session = spark_session(root)
    session.sparkContext.setLogLevel("ERROR")
    yield session
    session.stop()


@pytest.fixture
def iceberg_table(spark):
    ns = "t_" + uuid4().hex[:12]
    spark.sql(f"CREATE NAMESPACE lab.{ns}")
    table = f"lab.{ns}.orders"
    yield table
    spark.sql(f"DROP TABLE IF EXISTS {table} PURGE")
    spark.sql(f"DROP NAMESPACE lab.{ns}")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.failed:
        evidence(
            "failure-" + uuid4().hex,
            {
                "test": item.nodeid,
                "phase": report.when,
                "traceback": str(report.longrepr),
                "backend": os.getenv("LAB_BACKEND", "files"),
            },
        )
