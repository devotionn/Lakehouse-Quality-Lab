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
            ):
                out.write(f"{key}={token_hex(24)}\n")
    except FileExistsError:
        pass


def private_file(path: str, flags: int) -> int:
    import os

    return os.open(path, flags, 0o600)


if __name__ == "__main__":
    main()
