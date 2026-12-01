"""Bounded local HTTP client. Retried writes reuse the same idempotency key."""

import time
from collections.abc import Callable
from typing import Any
from uuid import uuid4
import httpx


class LabClient:
    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        client: httpx.Client | None = None,
        timeout: float = 10,
        retries: int = 2,
        sleep: Callable[[float], None] = time.sleep,
    ):
        if retries < 0:
            raise ValueError("retries must be nonnegative")
        self.url = base_url.rstrip("/")
        self.headers = {"Authorization": "Bearer " + token}
        self.client = client or httpx.Client(timeout=timeout)
        self.owned = client is None
        self.retries = retries
        self.sleep = sleep

    def close(self) -> None:
        if self.owned:
            self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _request(self, method: str, path: str, *, key: str | None = None, **kwargs: Any) -> Any:
        headers = dict(self.headers)
        if key is not None:
            headers["Idempotency-Key"] = key
        for attempt in range(self.retries + 1):
            try:
                response = self.client.request(method, self.url + path, headers=headers, **kwargs)
                if response.status_code in {502, 503, 504} and attempt < self.retries:
                    self.sleep(0.2 * 2**attempt)
                    continue
                response.raise_for_status()
                return response.json()
            except httpx.TransportError:
                if attempt >= self.retries:
                    raise
                self.sleep(0.2 * 2**attempt)
        raise RuntimeError("Retry loop exhausted")

    def submit(self, operation: str, *, key: str | None = None, **params: Any) -> dict:
        return self._request(
            "POST", "/jobs", key=key or uuid4().hex, json={"operation": operation, **params}
        )

    def status(self, job: str) -> dict:
        return self._request("GET", f"/jobs/{job}")

    def wait(self, job: str, timeout: float = 300) -> dict:
        deadline = time.monotonic() + timeout
        while True:
            state = self.status(job)
            if state["state"] in {"succeeded", "failed", "timed_out", "interrupted"}:
                return state
            if time.monotonic() >= deadline:
                raise TimeoutError(job)
            self.sleep(min(0.25, max(0, deadline - time.monotonic())))

    def rerun(self, job: str, *, key: str | None = None) -> dict:
        return self._request("POST", f"/jobs/{job}/rerun", key=key or uuid4().hex)

    def rules(self) -> list[dict]:
        return self._request("GET", "/rules")

    def reports(self, job: str) -> list[str]:
        return self._request("GET", f"/jobs/{job}/reports")

    def report(self, job: str, name: str) -> Any:
        return self._request("GET", f"/jobs/{job}/report", params={"name": name})
