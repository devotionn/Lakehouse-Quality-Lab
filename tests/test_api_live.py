"""Real CLI job runner through the HTTP contract on the persistence stack."""

from fastapi.testclient import TestClient
import pytest
from lakehouse_lab.api import create_app
from lakehouse_lab.runtime import evidence
from lakehouse_lab.sdk import LabClient

pytestmark = [pytest.mark.integration, pytest.mark.e2e]


def test_real_job_runner(tmp_path):
    app = create_app(tmp_path, {"admin": "integration-admin", "reader": "integration-reader"})
    with TestClient(app) as c, LabClient("http://testserver", "integration-admin", client=c) as a:
        ingest = a.submit("ingest", key="ingest")
        assert a.wait(ingest["id"])["state"] == "succeeded"
        assert a.submit("ingest", key="ingest")["id"] == ingest["id"]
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
        evidence(
            "api-live",
            {
                "ingest": a.status(ingest["id"]),
                "snapshot": done,
                "rules": summary,
                "retry": a.status(retry["id"]),
                "snapshot_id": meta["current_snapshot"],
            },
        )
