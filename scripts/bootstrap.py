from pathlib import Path
from secrets import token_hex


def main() -> None:
    try:
        with open(".env", "x", opener=private_file) as out:
            out.write(Path(".env.example").read_text())
            for key in (
                "MYSQL_PASSWORD",
                "MYSQL_ROOT_PASSWORD",
                "MINIO_SECRET_KEY",
                "LAB_API_ADMIN_TOKEN",
                "LAB_API_READER_TOKEN",
                "LAB_GOV_ADMIN_PASSWORD",
            ):
                out.write(f"{key}={token_hex(24)}\n")
    except FileExistsError:
        # Upgrade older local environments without rotating existing credentials.
        path = Path(".env")
        existing = {line.split("=", 1)[0] for line in path.read_text().splitlines() if "=" in line}
        missing = [
            key
            for key in ("LAB_API_ADMIN_TOKEN", "LAB_API_READER_TOKEN", "LAB_GOV_ADMIN_PASSWORD")
            if key not in existing
        ]
        if missing:
            with path.open("a") as out:
                for key in missing:
                    out.write(f"\n{key}={token_hex(24)}\n")


def private_file(path: str, flags: int) -> int:
    import os

    return os.open(path, flags, 0o600)


if __name__ == "__main__":
    main()
