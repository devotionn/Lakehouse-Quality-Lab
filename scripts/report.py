"""Generate an Allure HTML site from the exact CLI distribution."""

from pathlib import Path
import argparse
import subprocess
import zipfile
from jars import digest, download

VERSION = "2.34.1"
SHA256 = "6eb2e037604744d4ba1f9cad3676cf286974aca48f7839d9b2f7688e1efd79f2"
URL = f"https://repo.maven.apache.org/maven2/io/qameta/allure/allure-commandline/{VERSION}/allure-commandline-{VERSION}.zip"


def prepare() -> Path:
    cache = Path(".cache/allure")
    cache.mkdir(parents=True, exist_ok=True)
    archive = cache / "commandline.zip"
    if not archive.is_file() or digest(archive) != SHA256:
        temp = archive.with_suffix(".part")
        download(URL, temp)
        if digest(temp) != SHA256:
            raise ValueError("Allure CLI digest mismatch")
        temp.replace(archive)
    if digest(archive) != SHA256:
        raise ValueError("Allure CLI digest mismatch")
    return archive


def main() -> None:
    results = Path("artifacts/allure-results")
    if not any(results.glob("*-result.json")):
        raise SystemExit("No executed Allure results")
    archive = prepare()
    cache = archive.parent
    with zipfile.ZipFile(archive) as zipped:
        zipped.extractall(cache)
    subprocess.run(
        [
            "bash",
            str(cache / f"allure-{VERSION}/bin/allure"),
            "generate",
            str(results),
            "--clean",
            "-o",
            "artifacts/allure-report",
        ],
        check=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", action="store_true")
    if parser.parse_args().prepare:
        prepare()
    else:
        main()
