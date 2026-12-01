"""Real CLI job runner through the HTTP contract on the persistence stack."""

from contextlib import contextmanager
import os
import socket
import subprocess
import sys
import time

import httpx
import pytest
from lakehouse_lab.runtime import ROOT, db, evidence
from lakehouse_lab.sdk import LabClient

pytestmark = [pytest.mark.integration, pytest.mark.e2e]


@contextmanager
def server(tmp_path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {
        **os.environ,
        "LAB_API_DIR": str(tmp_path / "jobs"),
        "LAB_API_ADMIN_TOKEN": "integration-admin",
        "LAB_API_READER_TOKEN": "integration-reader",
        "PYTHONPATH": str(ROOT / "src"),
    }
    base = f"http://127.0.0.1:{port}"
    with (tmp_path / "api.log").open("w") as log:
        p = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "lakehouse_lab.api:app_factory",
                "--factory",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
            ],
            env=env,
            cwd=ROOT,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if p.poll() is not None:
                    raise RuntimeError("API server exited during startup")
                try:
                    if (
                        httpx.get(
                            base + "/rules",
                            headers={"Authorization": "Bearer integration-reader"},
                            timeout=1,
                        ).status_code
                        == 200
                    ):
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.2)
            else:
                raise TimeoutError("API never became ready")
            yield base
        finally:
            p.terminate()
            p.wait(timeout=60)


def test_real_job_runner(tmp_path):
    with db() as conn, conn.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM checkpoint")
        assert cursor.fetchone()[0] == 0, "API acceptance requires freshly seeded volumes"
    with server(tmp_path) as base, LabClient(base, "integration-admin") as a:
        ingest = a.submit("ingest", key="ingest")
        assert a.wait(ingest["id"])["state"] == "succeeded"
        assert a.submit("ingest", key="ingest")["id"] == ingest["id"]
        full_load = a.report(ingest["id"], "full-load.json")
        assert full_load["watermark"] == 0
        initial = a.report(ingest["id"], "manifest-1-0.json")
        assert initial["watermark"] == 0 and len(initial["snapshots"]) == 14
        snapshot = a.submit("snapshot", table="lab.ods.orders", key="snapshot")
        done = a.wait(snapshot["id"])
        assert done["state"] == "succeeded"
        meta = a.report(snapshot["id"], "metadata-inspector.json")
        assert meta["current_snapshot"] and meta["files"]["sample"]
        quality = a.submit("quality", key="quality")
        assert a.wait(quality["id"])["state"] == "succeeded"
        summary = a.report(quality["id"], "quality-summary.json")
        assert summary and set(summary.values()) == {"PASS"}
        retry = a.rerun(snapshot["id"], key="snapshot-retry")
        assert a.wait(retry["id"])["state"] == "succeeded"
        assert (
            a.report(retry["id"], "metadata-inspector.json")["current_snapshot"]
            == meta["current_snapshot"]
        )
        timed = a.submit("snapshot", table="lab.ods.orders", timeout=1, key="real-timeout")
        assert a.wait(timed["id"], timeout=30)["state"] == "timed_out"
        assert a.rules()
        with LabClient(base, "integration-reader") as reader:
            assert reader.status(snapshot["id"])["state"] == "succeeded"
            with pytest.raises(httpx.HTTPStatusError) as exc:
                reader.submit("ingest")
            assert exc.value.response.status_code == 403
        first_replay = a.submit("replay", key="delete-batch", high=4)
        assert a.wait(first_replay["id"])["state"] == "succeeded"
        deleted = a.report(first_replay["id"], "manifest-1-4.json")
        assert deleted["watermark"] == 4
        second_replay = a.submit("replay", key="final-batch", high=6)
        assert a.wait(second_replay["id"])["state"] == "succeeded"
        final = a.report(second_replay["id"], "manifest-1-6.json")
        assert final["watermark"] == 6
        assert (
            final["snapshots"]["lab.ads.operations"] != deleted["snapshots"]["lab.ads.operations"]
        )
        assert a.submit("replay", key="final-batch", high=6)["id"] == second_replay["id"]
        report_job = a.submit("snapshot", table="lab.ads.operations", key="ads-snapshot")
        assert a.wait(report_job["id"])["state"] == "succeeded"
        report = a.report(report_job["id"], "metadata-inspector.json")
        assert report["current_snapshot"] == final["snapshots"]["lab.ads.operations"]
        evidence(
            "api-live",
            {
                "ingest": a.status(ingest["id"]),
                "snapshot": done,
                "rules": summary,
                "retry": a.status(retry["id"]),
                "snapshot_id": meta["current_snapshot"],
                "timeout": a.status(timed["id"]),
                "transport": "loopback TCP / Uvicorn",
                "real_full_load": full_load,
                "first_replay_manifest": deleted,
                "second_replay_manifest": final,
            },
        )
