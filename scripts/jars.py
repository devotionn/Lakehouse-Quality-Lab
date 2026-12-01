"""Fetch versioned JVM artifacts and validate their pinned content before use."""

import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import urlopen
import shutil

ROOT = Path(__file__).resolve().parents[1]
DEST = Path(os.environ.get("LAB_JARS", ROOT / ".cache/jars"))


def download(url: str, path: Path) -> None:
    mirror = (
        url.replace("https://repo.maven.apache.org/", "https://repo1.maven.org/", 1)
        if urlparse(url).hostname == "repo.maven.apache.org"
        else url
    )
    for attempt in range(7):
        try:
            endpoint = url if attempt % 2 == 0 else mirror
            with urlopen(endpoint, timeout=180) as source, path.open("wb") as output:
                shutil.copyfileobj(source, output)
            return
        except HTTPError as exc:
            if exc.code not in (404, 429, 500, 502, 503, 504) or attempt == 6:
                raise
            retry_after = exc.headers.get("Retry-After", "")
            delay = min(90, int(retry_after)) if retry_after.isdigit() else min(60, 3 * 2**attempt)
        except (URLError, TimeoutError):
            if attempt == 6:
                raise
            delay = min(60, 3 * 2**attempt)
        print(f"Retrying pinned artifact after {delay}s", flush=True)
        time.sleep(delay)


def main(manifest: str = "jars.json") -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    for item in json.loads((ROOT / "config" / manifest).read_text()):
        path = DEST / item["url"].rsplit("/", 1)[-1]
        if path.exists() and digest(path) == item["sha256"]:
            path.chmod(0o644)
            continue
        with tempfile.NamedTemporaryFile(dir=DEST, delete=False) as output:
            tmp = Path(output.name)
        try:
            download(item["url"], tmp)
            if digest(tmp) != item["sha256"]:
                raise ValueError(f"Unexpected SHA-256 for {path.name}")
            tmp.chmod(0o644)
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--paimon", action="store_true")
    p.add_argument("--kyuubi", action="store_true")
    args = p.parse_args()
    main("paimon-jars.json" if args.paimon else "kyuubi-jars.json" if args.kyuubi else "jars.json")
