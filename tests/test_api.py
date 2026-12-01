import threading
from concurrent.futures import ThreadPoolExecutor
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from lakehouse_lab.api import create_app, JobStore, JobRequest
from lakehouse_lab.sdk import LabClient

pytestmark = pytest.mark.unit


@pytest.fixture
def manager(tmp_path):
    started, release = threading.Event(), threading.Event()

    def run(request, directory):
        started.set()
        if request.operation == "ingest":
            assert release.wait(5)
            return "succeeded"
        if request.operation == "quality":
            (directory / "quality-summary.json").write_text('{"rule":"FAIL"}')
            return "failed"
        if request.operation == "snapshot":
            return "timed_out"
        return "succeeded"

    app = create_app(tmp_path, {"admin": "admin-test", "reader": "reader-test"}, run)
    with TestClient(app) as client:
        yield client, started, release
        release.set()


def sdk(client, token="admin-test"):
    return LabClient("http://testserver", token, client=client, sleep=lambda _: time.sleep(0.01))


def test_permissions_and_validation(manager):
    c, _, _ = manager
    assert c.get("/jobs/missing").status_code == 401
    reader = sdk(c, "reader-test")
    assert reader.rules()
    assert (
        c.post(
            "/jobs",
            headers={"Authorization": "Bearer reader-test", "Idempotency-Key": "one"},
            json={"operation": "ingest"},
        ).status_code
        == 403
    )
    admin = {"Authorization": "Bearer admin-test", "Idempotency-Key": "bad"}
    for bad in (
        {"operation": "replay", "high": 0},
        {"operation": "unknown"},
        {"operation": "snapshot", "table": "not.a.valid.table"},
        {"operation": "ingest", "command": "some command"},
    ):
        assert c.post("/jobs", headers=admin, json=bad).status_code == 422
    assert c.get("/jobs/missing", headers=admin).status_code == 404


def test_idempotency_and_transitions(manager):
    c, started, release = manager
    a = sdk(c)
    try:
        job = a.submit("ingest", key="stable")
        assert started.wait(3)
        assert a.status(job["id"])["state"] == "running"
        with ThreadPoolExecutor(4) as pool:
            ids = list(pool.map(lambda _: a.submit("ingest", key="stable")["id"], range(4)))
        assert ids == [job["id"]] * 4
        with pytest.raises(httpx.HTTPStatusError) as error:
            a.submit("replay", key="stable", high=4)
        assert error.value.response.status_code == 409
        with pytest.raises(TimeoutError):
            a.wait(job["id"], timeout=0.05)
    finally:
        release.set()
    assert a.wait(job["id"], timeout=5)["state"] == "succeeded"


def test_failure_reports_and_rerun(manager):
    c, _, _ = manager
    a = sdk(c)
    bad = a.submit("quality", key="first")
    assert a.wait(bad["id"], timeout=5)["state"] == "failed"
    assert a.report(bad["id"], "quality-summary.json") == {"rule": "FAIL"}
    again = a.rerun(bad["id"], key="retry")
    assert again["parent_id"] == bad["id"] and again["id"] != bad["id"]
    assert a.wait(again["id"], timeout=5)["state"] == "failed"
    timeout = a.submit("snapshot", key="timeout", table="lab.ods.orders")
    assert a.wait(timeout["id"], timeout=5)["state"] == "timed_out"
    with pytest.raises(httpx.HTTPStatusError):
        a.report(timeout["id"], "missing.json")


def test_sdk_transport_retry():
    calls = []

    def handler(request):
        calls.append(request.headers["Idempotency-Key"])
        if len(calls) == 1:
            raise httpx.ReadTimeout("lost reply", request=request)
        return httpx.Response(202, json={"id": "job", "state": "queued"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        a = LabClient("http://lab", "token", client=c, sleep=lambda _: None)
        assert a.submit("ingest", key="same")["id"] == "job"
    assert calls == ["same", "same"]


def test_durable_restart_recovery(tmp_path):
    store = JobStore(tmp_path)
    request = JobRequest(operation="ingest")
    first, created = store.submit(request, "first", None)
    assert created
    store.transition(first["id"], "queued", "running")
    second, _ = store.submit(request, "second", None)
    third, _ = store.submit(request, "third", None)
    store.transition(third["id"], "queued", "running")
    store.transition(third["id"], "running", "succeeded")

    reopened = JobStore(tmp_path)
    reopened.recover()
    assert reopened.get(first["id"])["state"] == "interrupted"
    assert reopened.get(second["id"])["state"] == "interrupted"
    assert reopened.get(third["id"])["state"] == "succeeded"
    again, created = reopened.submit(request, "first", None)
    assert not created and again["id"] == first["id"]
    with pytest.raises(RuntimeError):
        reopened.transition(first["id"], "queued", "running")
