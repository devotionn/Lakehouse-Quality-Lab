import json
import platform
import shutil
import subprocess
import sys


def probe(args: list[str]) -> dict:
    if not shutil.which(args[0]):
        return {"available": False}
    p = subprocess.run(args, capture_output=True, text=True, timeout=20)
    return {
        "available": p.returncode == 0,
        "version": (p.stdout + p.stderr).strip().splitlines()[:2],
    }


if __name__ == "__main__":
    checks = {
        key: probe(args)
        for key, args in {
            "java": ["java", "-version"],
            "docker": ["docker", "version", "--format", "{{.Server.Version}}"],
            "compose": ["docker", "compose", "version"],
            "uv": ["uv", "--version"],
        }.items()
    }
    print(
        json.dumps(
            {
                "architecture": platform.machine(),
                "python": sys.version,
                "disk_free_gib": shutil.disk_usage(".").free // 2**30,
                "tools": checks,
            },
            indent=2,
        )
    )
    sys.exit(0 if all(v["available"] for v in checks.values()) else 1)
