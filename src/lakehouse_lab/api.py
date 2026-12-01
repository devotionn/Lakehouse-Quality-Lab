"""Single-process local administration API with durable job state and fixed operations."""

from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, contextmanager
import hmac
import json
import os
from pathlib import Path
import re
import signal
import sqlite3
import subprocess
import sys
import time
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, model_validator
import yaml

from .runtime import ROOT, safe_table

State = Literal["queued", "running", "succeeded", "failed", "timed_out", "interrupted"]
TERMINAL = {"succeeded", "failed", "timed_out", "interrupted"}
KEY = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")


class JobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    operation: Literal["ingest", "replay", "quality", "snapshot"]
    high: int | None = Field(None, ge=1, le=2**63 - 1)
    table: str | None = None
    timeout: int = Field(300, ge=1, le=1800)

    @model_validator(mode="after")
    def validate_operation(self) -> "JobRequest":
        if (self.operation == "replay") != (self.high is not None):
            raise ValueError("high is required only for replay")
        if (self.operation == "snapshot") != (self.table is not None):
            raise ValueError("table is required only for snapshot")
        if self.table:
            safe_table(self.table)
        return self


Runner = Callable[[JobRequest, Path], State]


def run_cli(request: JobRequest, directory: Path) -> State:
    operation = "inspect" if request.operation == "snapshot" else request.operation
    args = [sys.executable, "-m", "lakehouse_lab.cli", operation]
    if request.high is not None:
        args += ["--high", str(request.high)]
    if request.table is not None:
        args += ["--table", request.table]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "LAB_ARTIFACTS": str(directory)}
    with (directory / "execution.log").open("w") as output:
        process = subprocess.Popen(
            args, cwd=ROOT, env=env, stdout=output, stderr=subprocess.STDOUT, start_new_session=True
        )
        try:
            return "succeeded" if process.wait(timeout=request.timeout) == 0 else "failed"
        except subprocess.TimeoutExpired:
            # The process group consists of this job's Python and Spark children.
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            return "timed_out"


class JobStore:
    def __init__(self, directory: Path):
        self.root = directory.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "jobs.sqlite3"
        with self.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, idem TEXT UNIQUE NOT NULL, request TEXT NOT NULL,
                state TEXT NOT NULL, parent_id TEXT, created REAL NOT NULL, updated REAL NOT NULL)""")

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def recover(self) -> None:
        with self.connection() as db:
            db.execute(
                "UPDATE jobs SET state='interrupted', updated=? WHERE state IN ('queued','running')",
                (time.time(),),
            )

    def submit(self, request: JobRequest, key: str, parent: str | None) -> tuple[dict, bool]:
        body = request.model_dump_json()
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM jobs WHERE idem=?", (key,)).fetchone()
            if row:
                if row["request"] != body or row["parent_id"] != parent:
                    raise HTTPException(409, "Idempotency key already used for another request")
                return self.public(row), False
            job = uuid4().hex
            now = time.time()
            db.execute(
                "INSERT INTO jobs VALUES (?,?,?,?,?,?,?)",
                (job, key, body, "queued", parent, now, now),
            )
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job,)).fetchone()
            return self.public(row), True

    @staticmethod
    def public(row: sqlite3.Row) -> dict:
        data = dict(row)
        data.pop("idem")
        data["request"] = json.loads(data["request"])
        return data

    def get(self, job: str) -> dict:
        with self.connection() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job,)).fetchone()
        if row is None:
            raise HTTPException(404, "Unknown job")
        return self.public(row)

    def transition(self, job: str, old: State, new: State) -> None:
        with self.connection() as db:
            cursor = db.execute(
                "UPDATE jobs SET state=?,updated=? WHERE id=? AND state=?",
                (new, time.time(), job, old),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Invalid job transition")

    def directory(self, job: str) -> Path:
        return self.root / UUID(job).hex

    def execute(self, job: str, runner: Runner) -> None:
        self.transition(job, "queued", "running")
        state: State = "failed"
        try:
            directory = self.directory(job)
            directory.mkdir()
            state = runner(JobRequest.model_validate(self.get(job)["request"]), directory)
            if state not in TERMINAL:
                state = "failed"
        except Exception:
            state = "failed"
        finally:
            self.transition(job, "running", state)


def create_app(root: Path, tokens: dict[str, str], runner: Runner = run_cli) -> FastAPI:
    if not tokens.get("admin") or not tokens.get("reader") or tokens["admin"] == tokens["reader"]:
        raise ValueError("Configure two distinct nonempty API credentials")
    store = JobStore(root)
    pool = ThreadPoolExecutor(1)
    auth = HTTPBearer(auto_error=False)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        # The API is intentionally single-process. The lock prevents two supervisors
        # from independently recovering and dispatching the same durable queue.
        import fcntl

        with (store.root / "supervisor.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            store.recover()
            try:
                yield
            finally:
                pool.shutdown(wait=True)

    app = FastAPI(title="Lakehouse Quality Lab", version="0.2.0", lifespan=lifespan)

    def role(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(auth)]) -> str:
        if credentials is not None:
            for name, value in tokens.items():
                if hmac.compare_digest(credentials.credentials.encode(), value.encode()):
                    return name
        raise HTTPException(401, "Invalid credentials", headers={"WWW-Authenticate": "Bearer"})

    def admin(identity: Annotated[str, Depends(role)]) -> None:
        if identity != "admin":
            raise HTTPException(403, "Administrator required")

    def enqueue(body: JobRequest, key: str, parent: str | None = None) -> dict:
        if not KEY.fullmatch(key):
            raise HTTPException(422, "Invalid Idempotency-Key")
        job, created = store.submit(body, key, parent)
        if created:
            pool.submit(store.execute, job["id"], runner)
        return job

    @app.post("/jobs", status_code=202, dependencies=[Depends(admin)])
    def submit(body: JobRequest, idempotency_key: Annotated[str, Header()]) -> dict:
        return enqueue(body, idempotency_key)

    @app.get("/jobs/{job}", dependencies=[Depends(role)])
    def status(job: str) -> dict:
        return store.get(job)

    @app.post("/jobs/{job}/rerun", status_code=202, dependencies=[Depends(admin)])
    def rerun(job: str, idempotency_key: Annotated[str, Header()]) -> dict:
        old = store.get(job)
        if old["state"] not in TERMINAL:
            raise HTTPException(409, "Job is still active")
        return enqueue(JobRequest.model_validate(old["request"]), idempotency_key, job)

    @app.get("/rules", dependencies=[Depends(role)])
    def rules() -> list[dict]:
        return yaml.safe_load((ROOT / "config/lakehouse-rules.yml").read_text())["rules"]

    @app.get("/jobs/{job}/reports", dependencies=[Depends(role)])
    def reports(job: str) -> list[str]:
        store.get(job)
        directory = store.directory(job)
        return sorted(
            str(p.relative_to(directory))
            for p in directory.rglob("*.json")
            if p.is_file() and not p.is_symlink()
        )

    @app.get("/jobs/{job}/report", dependencies=[Depends(role)])
    def report(job: str, name: str) -> Any:
        allowed = reports(job)
        if name not in allowed:
            raise HTTPException(404, "Unknown report")
        directory = store.directory(job)
        target = (directory / name).resolve()
        if not target.is_relative_to(directory) or target.stat().st_size > 8 * 1024 * 1024:
            raise HTTPException(413, "Report unavailable")
        # Only explicitly produced JSON artifacts are available, never raw service logs.
        return json.loads(target.read_text())

    return app


def app_factory() -> FastAPI:
    return create_app(
        Path(os.getenv("LAB_API_DIR", "artifacts/api")),
        {"admin": os.environ["LAB_API_ADMIN_TOKEN"], "reader": os.environ["LAB_API_READER_TOKEN"]},
    )
