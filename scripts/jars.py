"""Fetch versioned JVM artifacts and validate their pinned content before use."""

import hashlib
import json
import os
from pathlib import Path
import tempfile
from urllib.request import urlopen
import shutil

ROOT = Path(__file__).resolve().parents[1]
DEST = Path(os.environ.get("LAB_JARS", ROOT / ".cache/jars"))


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
            with urlopen(item["url"], timeout=180) as source, tmp.open("wb") as output_file:
                shutil.copyfileobj(source, output_file)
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
