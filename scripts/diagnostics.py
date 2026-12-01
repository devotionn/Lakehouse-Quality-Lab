"""Collect last service log lines on a failing isolated CI run; redact lab secrets."""

import os
from pathlib import Path
import re
import subprocess
from lakehouse_lab.runtime import evidence


def scrub(text: str) -> str:
    for key in ("MYSQL_PASSWORD", "MYSQL_ROOT_PASSWORD", "MINIO_SECRET_KEY"):
        value = os.getenv(key)
        if value:
            text = text.replace(value, "[redacted]")
    return "\n".join(
        "[credential-bearing line redacted]"
        if re.search(r"(?i)temporary password|rootpass:|accesskey:|secretkey:|authorization:", line)
        else line
        for line in text.splitlines()
    )


if __name__ == "__main__":
    root = Path("artifacts")
    root.mkdir(exist_ok=True)
    p = subprocess.run(
        ["docker", "compose", "logs", "--no-color", "--tail", "120", "mysql", "minio"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    (root / "container-log.txt").write_text(scrub(p.stdout + p.stderr))
    evidence("diagnostics", {"compose_log_exit": p.returncode, "backend": "mysql-minio"})
