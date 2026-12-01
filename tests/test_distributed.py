"""Run a real master/two-worker cluster. Interrupt only its owned containers."""

import json
import os
import subprocess
import time
from uuid import uuid4

import httpx
import pytest

from lakehouse_lab.runtime import ROOT, evidence

pytestmark = [pytest.mark.integration, pytest.mark.chaos]
BASE = ROOT / "artifacts/distributed"
COMPOSE = ["docker", "compose", "--profile", "distributed"]


def compose(*args):
    return subprocess.run(
        [*COMPOSE, *args], cwd=ROOT, text=True, capture_output=True, check=True, timeout=120
    ).stdout


def wait_until(predicate, seconds=90):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            result = predicate()
            if result:
                return result
        except (httpx.HTTPError, FileNotFoundError):
            pass
        time.sleep(0.5)
    raise TimeoutError("Cluster condition did not become true")


def workers():
    response = httpx.get("http://127.0.0.1:17080/json/", timeout=3)
    response.raise_for_status()
    return [w for w in response.json()["workers"] if w["state"] == "ALIVE"]


def owned_worker(service):
    cid = compose("ps", "-q", service).strip()
    labels = json.loads(
        subprocess.check_output(
            ["docker", "inspect", "--format", "{{json .Config.Labels}}", cid], text=True
        )
    )
    assert labels["com.docker.compose.project.working_dir"] == str(ROOT)
    assert labels["com.docker.compose.service"] == service


def kill_executor(service):
    # Enumerate only the single Spark executor process in the owned worker container.
    p = compose("exec", "-T", service, "ps", "-eo", "pid,comm,args")
    pids = [
        int(line.split()[0])
        for line in p.splitlines()
        if len(line.split()) > 2
        and line.split()[1] == "java"
        and "org.apache.spark.executor.CoarseGrainedExecutorBackend" in line
    ]
    assert len(pids) == 1, pids
    compose("exec", "-T", service, "kill", "-KILL", str(pids[0]))
    return pids[0]


def events(directory):
    for path in (directory / "events").iterdir():
        if path.is_file() and not path.name.startswith("."):
            for line in path.read_text().splitlines():
                yield json.loads(line)


@pytest.mark.parametrize("case", ["executor", "worker", "shuffle"])
def test_distributed_reliability(case):
    wait_until(lambda: len(workers()) == 2)
    owned_worker("spark-worker-a")
    directory = BASE / (case + "-" + uuid4().hex[:10])
    directory.mkdir(mode=0o777, parents=True)
    directory.chmod(0o777)
    (directory / "events").mkdir(mode=0o777)
    (directory / "events").chmod(0o777)
    mounted = "/lab/artifacts/distributed/" + directory.name
    args = [
        *COMPOSE,
        "run",
        "--rm",
        "-T",
        "--no-deps",
        "--use-aliases",
        "spark-driver",
        "--master",
        "spark://spark-master:7077",
        "--driver-memory",
        "768m",
        "--executor-memory",
        "512m",
        "--executor-cores",
        "1",
        "--total-executor-cores",
        "2",
        "--conf",
        "spark.driver.host=spark-driver",
        "--conf",
        "spark.driver.bindAddress=0.0.0.0",
        "--conf",
        "spark.task.maxFailures=4",
        "--conf",
        "spark.eventLog.enabled=true",
        "--conf",
        "spark.eventLog.compress=false",
        "--conf",
        "spark.eventLog.rolling.enabled=false",
        "--conf",
        f"spark.eventLog.dir=file:{mounted}/events",
        "--conf",
        "spark.redaction.regex=(?i)secret|password|token|access[.]?key",
        "--jars",
        ",".join(
            "/lab-jars/" + p.name
            for p in (ROOT / ".cache/jars").glob("*.jar")
            if p.name.startswith(("iceberg-", "mysql-"))
        ),
        "/lab/workload.py",
        mounted,
        case,
    ]
    pid = None
    with (directory / "driver.log").open("w") as log:
        process = subprocess.Popen(args, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        try:
            prefix = "map" if case == "shuffle" else "task"

            def ready():
                if process.poll() is not None:
                    raise RuntimeError(f"Driver exited early; inspect {directory.name}")
                return (
                    list(directory.glob(prefix + "-spark-worker-a-*"))
                    and list(directory.glob(prefix + "-spark-worker-b-*"))
                    and (case != "shuffle" or (directory / "shuffle-ready").exists())
                )

            wait_until(ready, 120)
            if case == "executor":
                pid = kill_executor("spark-worker-a")
            else:
                compose("stop", "-t", "2", "spark-worker-a")
                wait_until(lambda: len(workers()) == 1, 120)
            (directory / "release").touch()
            assert process.wait(timeout=240) == 0
        except Exception:
            log.flush()
            message = (directory / "driver.log").read_text(errors="replace")
            for key in ("MYSQL_PASSWORD", "MINIO_SECRET_KEY"):
                if value := os.getenv(key):
                    message = message.replace(value, "[redacted]")
            evidence(
                "distributed-failure-" + case, {"scenario": case, "driver_tail": message[-16000:]}
            )
            print(message[-6000:])
            raise
        finally:
            (directory / "release").touch()
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            if case != "executor":
                compose("up", "-d", "spark-worker-a")
                wait_until(lambda: len(workers()) == 2, 120)
    result = json.loads((directory / "result.json").read_text())
    event_rows = list(events(directory))
    removed = [
        e["Executor ID"] for e in event_rows if e.get("Event") == "SparkListenerExecutorRemoved"
    ]
    reasons = [
        e.get("Task End Reason", {}) for e in event_rows if e.get("Event") == "SparkListenerTaskEnd"
    ]
    assert removed, "No observed executor loss"
    if case == "shuffle":
        fetch_failed = any(x.get("Reason") == "FetchFailed" for x in reasons)
        maps = result["maps"]
        # Lost map output may be proactively recomputed, instead of causing a failed fetch.
        assert len(maps) > 2 or fetch_failed, maps
        result.update(fetch_failed=fetch_failed, map_execution_count=len(maps))
    evidence(
        "distributed-" + case,
        {
            "scenario": case,
            "executor_pid": pid,
            "removed": removed,
            "result": result,
            "backend": "standalone",
            "event_log": str(directory.relative_to(ROOT) / "events"),
        },
    )
