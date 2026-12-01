"""Interrupt exactly one owned Compose dependency, restore it, reconcile SQL and files."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import time
from typing import Any
from uuid import uuid4
from lakehouse_lab.runtime import db, evidence, spark_session, storage


def compose(*args: str) -> str:
    return subprocess.run(
        ["docker", "compose", *args], check=True, text=True, capture_output=True, timeout=240
    ).stdout.strip()


def assert_ownership(service: str) -> None:
    if (
        service not in ("mysql", "minio")
        or os.getenv("MYSQL_HOST") != "127.0.0.1"
        or not os.getenv("MINIO_ENDPOINT", "").startswith("127.0.0.1:")
    ):
        raise ValueError("This exercise requires the local lab services")
    cid = compose("ps", "-q", service)
    if not cid:
        raise RuntimeError("Lab dependency is down")
    # Select only label data; environment variables may contain credentials.
    labels = json.loads(
        subprocess.check_output(
            ["docker", "inspect", "--format", "{{json .Config.Labels}}", cid], text=True
        )
    )
    if (
        Path(labels["com.docker.compose.project.working_dir"]).resolve() != Path.cwd().resolve()
        or labels["com.docker.compose.service"] != service
    ):
        raise RuntimeError("Container is owned by another checkout")
    port = 3306 if service == "mysql" else 9000
    endpoint = compose("port", service, str(port))
    wanted = (
        f"127.0.0.1:{os.environ['MYSQL_PORT']}"
        if service == "mysql"
        else os.environ["MINIO_ENDPOINT"]
    )
    if endpoint != wanted:
        raise ValueError("Probe endpoint disagrees with Compose mapping")


def reconcile(s: Any) -> dict:
    s.sql("REFRESH TABLE lab.ods.orders")
    totals = (
        s.sql(
            "SELECT count(*) n,sum(amount_cents) cents,count(DISTINCT id) keys FROM lab.ods.orders"
        )
        .first()
        .asDict()
    )
    with db() as c, c.cursor() as cur:
        cur.execute("SELECT count(*),sum(amount_cents),count(DISTINCT id) FROM orders")
        assert cur.fetchone() == (totals["n"], totals["cents"], totals["keys"])
        cur.execute("SELECT seq FROM checkpoint WHERE id=1")
        cp = cur.fetchone()
        if cp is None:
            raise RuntimeError("Missing full-load checkpoint")
    return {
        **totals,
        "checkpoint": cp[0],
        "snapshot": s.sql(
            "SELECT snapshot_id FROM lab.ods.orders.history ORDER BY made_current_at DESC LIMIT 1"
        ).first()[0],
    }


def exercise(service: str) -> None:
    assert_ownership(service)
    s = spark_session()
    try:
        before = reconcile(s)
        try:
            compose("stop", "-t", "5", service)
            try:
                if service == "minio":
                    storage().bucket_exists("warehouse")
                else:
                    with db() as conn:
                        conn.ping(reconnect=False)
            except Exception as exc:
                failure = type(exc).__name__
            else:
                raise AssertionError("Dependency still reachable after stop")
        finally:
            start = time.monotonic()
            compose("up", "-d", "--wait", "--wait-timeout", "120", service)
        # Reopen the catalog pool after its database connections were invalidated.
        if service == "mysql":
            s.stop()
            s = spark_session()
        after = reconcile(s)
        record = {
            "service": service,
            "observed_outage": failure,
            "before": before,
            "after": after,
            "recovery_seconds": time.monotonic() - start,
        }
        evidence("chaos-" + service + "-" + uuid4().hex, record)
        assert before == after, record
    finally:
        s.stop()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("service", choices=["mysql", "minio"])
    exercise(p.parse_args().service)
