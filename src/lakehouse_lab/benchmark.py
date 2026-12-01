"""Bounded SQL workloads with raw wall-clock measurements and explicit cache policy."""

import argparse
import json
import math
import os
import platform
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from uuid import uuid4
from .runtime import evidence, spark_session


def percentile(samples: list[float], p: float) -> float:
    if not samples or not 0 < p <= 1:
        raise ValueError("positive percentile and nonempty sample required")
    return sorted(samples)[math.ceil(p * len(samples)) - 1]


def environment() -> dict:
    def file(path: str) -> str | None:
        try:
            return Path(path).read_text().strip()
        except OSError:
            return None

    def lines(path: str, keys: tuple[str, ...]) -> list[str]:
        return list(
            dict.fromkeys(x for x in (file(path) or "").splitlines() if x.startswith(keys))
        )[:3]

    return {
        "arch": platform.machine(),
        "os": platform.platform(),
        "python": platform.python_version(),
        "pyspark": version("pyspark"),
        "cpu_count": os.cpu_count(),
        "cpu": lines("/proc/cpuinfo", ("model name", "Hardware")),
        "memory": lines("/proc/meminfo", ("MemTotal",)),
        "cgroup_memory_limit": file("/sys/fs/cgroup/memory.max"),
        "cgroup_cpu": file("/sys/fs/cgroup/cpu.max"),
        "java": subprocess.run(
            ["java", "-version"], capture_output=True, text=True, check=True
        ).stderr.strip(),
    }


def resource_sample(pid: int) -> dict:
    # Linux measurements are cumulative process counters and current RSS, not host totals.
    root = Path(f"/proc/{pid}")
    try:
        stat = (root / "stat").read_text().split(") ", 1)[1].split()
        io = dict(line.split(": ", 1) for line in (root / "io").read_text().splitlines())
        rss = next(
            line for line in (root / "status").read_text().splitlines() if line.startswith("VmRSS")
        )
        return {
            "cpu_seconds": (int(stat[11]) + int(stat[12])) / os.sysconf("SC_CLK_TCK"),
            "rss_kib": int(rss.split()[1]),
            "read_bytes": int(io["read_bytes"]),
            "write_bytes": int(io["write_bytes"]),
        }
    except (OSError, StopIteration):
        return {"available": False}


def run(s: Any, n: int, rounds: int, workers: int, backend: str) -> dict:
    if min(n, rounds, workers) < 1:
        raise ValueError("Positive rows, rounds and concurrency required")
    ns = "bench_" + uuid4().hex[:10]
    table = "lab." + ns + ".orders"
    observations: list[dict[str, Any]] = []
    pid = int(s._jvm.java.lang.ProcessHandle.current().pid())

    def measure(name: str, fn: Any, rows: int | None = None) -> Any:
        before = resource_sample(pid)
        started = time.perf_counter()
        value = fn()
        seconds = time.perf_counter() - started
        observations.append(
            {
                "workload": name,
                "seconds": seconds,
                "rows_per_second": rows / seconds if rows is not None else None,
                "process_before": before,
                "process_after": resource_sample(pid),
            }
        )
        return value

    def files() -> dict:
        return (
            s.sql(
                f"SELECT count(*) files,sum(CASE WHEN file_size_in_bytes<1048576 THEN 1 ELSE 0 END)/count(*) small_file_ratio FROM {table}.files"
            )
            .first()
            .asDict()
        )

    s.sql(f"CREATE NAMESPACE lab.{ns}")
    try:

        def query(sql: str) -> Any:
            return s.sql(sql).first()

        for i in range(rounds):
            measure(
                "full_generated_write",
                lambda: s.sql(
                    f"CREATE OR REPLACE TABLE {table} USING iceberg PARTITIONED BY (bucket(2,id)) AS SELECT id,id%4 city,id%1000 cents FROM range({n})"
                ),
                n,
            )
            for j in range(3):
                measure(
                    "incremental_append",
                    lambda j=j: s.sql(f"INSERT INTO {table} VALUES ({n + j},{j},100)"),
                    1,
                )
            before = files()

            def aggregate():
                return query(f"SELECT sum(cents) total,count(*) n FROM {table}")

            expected = measure("aggregate_before", aggregate)
            if expected.n != n + 3:
                raise ValueError("write reconciliation failed")
            measure("point_lookup", lambda: query(f"SELECT cents FROM {table} WHERE id=1"))
            measure(
                "join",
                lambda: query(f"SELECT sum(cents) FROM {table} o JOIN range(4) d ON o.city=d.id"),
            )

            def parallel(_):
                started = time.perf_counter()
                result = s.newSession().sql(f"SELECT sum(cents) FROM {table}").first()[0]
                if result != expected.total:
                    raise ValueError("concurrent read mismatch")
                return time.perf_counter() - started

            with ThreadPoolExecutor(workers) as pool:
                concurrent = measure(
                    "concurrent_group", lambda: list(pool.map(parallel, range(workers)))
                )
            for latency in concurrent:
                observations.append({"workload": "concurrent_query", "seconds": latency})
            measure(
                "compaction",
                lambda: s.sql(
                    f"CALL lab.system.rewrite_data_files(table=>'{ns}.orders',options=>map('min-input-files','2','rewrite-all','true'))"
                ).first(),
            )
            if measure("aggregate_after", aggregate) != expected:
                raise ValueError("compaction changed result")
            observations.append({"round": i + 1, "before": before, "after": files()})
        names = {m["workload"] for m in observations if "seconds" in m}
        return {
            "hardware": environment(),
            "software": {
                "spark": s.version,
                "jvm_jars": json.loads(Path("config/jars.json").read_text()),
            },
            "backend": backend,
            "rows": n,
            "workers": workers,
            "rounds": rounds,
            "cache": "uncontrolled OS/JVM caches, first round includes warmup",
            "container_limits": "none for file backend; mysql 768MiB/1CPU, minio 640MiB/1CPU for default Compose",
            "limits": "Synthetic Spark writes exclude source JDBC and ingestion orchestration. Small samples make upper percentiles unstable. RSS endpoint measurements do not measure peak memory.",
            "raw": observations,
            "nearest_rank_seconds": {
                name: {
                    str(p): percentile(
                        [m["seconds"] for m in observations if m.get("workload") == name], p
                    )
                    for p in (0.5, 0.95, 0.99)
                }
                for name in sorted(names)
            },
        }
    finally:
        s.sql(f"DROP TABLE IF EXISTS {table} PURGE")
        s.sql(f"DROP NAMESPACE lab.{ns}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--rows", type=int, default=1000)
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--backend", choices=["files", "mysql-minio"], default="files")
    a = p.parse_args()
    with TemporaryDirectory() as tmp:
        s = spark_session(Path(tmp) if a.backend == "files" else None)
        try:
            print(
                evidence("benchmark-" + uuid4().hex, run(s, a.rows, a.rounds, a.workers, a.backend))
            )
        finally:
            s.stop()
