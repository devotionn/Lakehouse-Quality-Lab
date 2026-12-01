"""Run a real Kyuubi JDBC client against the isolated gateway and Spark engine."""

import os
import subprocess
import time

import pytest

from lakehouse_lab.dataset import golden
from lakehouse_lab.runtime import ROOT, evidence

pytestmark = [pytest.mark.integration, pytest.mark.compatibility]


def test_real_jdbc(spark):
    expected = golden(int(os.environ["LAB_SIZE"]), int(os.environ["LAB_SEED"]))
    rows = spark.sql("SELECT count(*) n,sum(amount_cents) gross FROM lab.ods.orders").first()
    assert tuple(rows) == (expected["orders"], expected["gross_cents"])
    jar = ROOT / ".cache/jars/kyuubi-hive-jdbc-shaded-1.12.0.jar"
    assert jar.is_file()
    started = time.monotonic()
    result = subprocess.run(
        [
            "java",
            "--class-path",
            str(jar),
            str(ROOT / "infra/GatewayContract.java"),
            str(rows.n),
            str(rows.gross),
        ],
        capture_output=True,
        text=True,
        timeout=480,
    )
    # Publish the assertion output and return code; do not expose raw server logs.
    checks = [line for line in result.stdout.splitlines() if line.startswith("PASS ")]
    payload = {
        "checks": checks,
        "spark": dict(n=rows.n, gross_cents=rows.gross),
        "exit_code": result.returncode,
        "elapsed_seconds": time.monotonic() - started,
    }
    evidence("kyuubi-jdbc", payload)
    err = result.stderr
    for key in ("MYSQL_PASSWORD", "MINIO_SECRET_KEY"):
        err = err.replace(os.environ[key], "[redacted]")
    assert result.returncode == 0, err[-8000:]
    assert len(checks) >= 11
    # Kyuubi CONNECTION engines must stop after their JDBC sessions close.
    deadline = time.monotonic() + 60
    observed = []
    while time.monotonic() < deadline:
        p = subprocess.run(
            ["docker", "compose", "exec", "-T", "kyuubi", "ps", "-eo", "comm,args"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        observed = [
            line
            for line in p.stdout.splitlines()
            if line.strip().startswith("java")
            and "org.apache.kyuubi.engine.spark.SparkSQLEngine" in line
        ]
        if not observed:
            break
        time.sleep(2)
    evidence("kyuubi-lifecycle", {"remaining_spark_engine_processes": len(observed)})
    assert not observed, "CONNECTION engine did not exit after session close"
