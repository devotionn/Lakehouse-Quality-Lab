"""Inspect actual Iceberg metadata. Large lists are bounded and marked truncated."""

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, unquote
from .runtime import safe_table, storage


def metadata_json(location: str) -> dict:
    uri = urlparse(location)
    if uri.scheme in ("file", ""):
        return json.loads(Path(unquote(uri.path)).read_text())
    if uri.scheme == "s3" and uri.netloc == "warehouse":
        response = storage().get_object(uri.netloc, uri.path.lstrip("/"))
        try:
            return json.load(response)
        finally:
            response.close()
            response.release_conn()
    raise ValueError(f"Unsupported warehouse URI scheme {uri.scheme}")


def inspect(spark: Any, table: str) -> dict[str, Any]:
    safe_table(table)

    def sample(query: str) -> dict:
        rows = spark.sql(query).take(11)
        return {
            "sample": [r.asDict(recursive=True) for r in rows[:10]],
            "truncated": len(rows) > 10,
        }

    log = spark.sql(
        f"SELECT file FROM {table}.metadata_log_entries ORDER BY timestamp DESC,file DESC LIMIT 1"
    ).first()
    if log is None:
        raise ValueError("Missing metadata log")
    meta = metadata_json(log.file)
    return {
        "table": table,
        "metadata_file": log.file,
        "format_version": meta["format-version"],
        "current_snapshot": meta.get("current-snapshot-id"),
        "schemas": [s["schema-id"] for s in meta["schemas"]],
        "specs": [s["spec-id"] for s in meta["partition-specs"]],
        "snapshots": sample(
            f"SELECT snapshot_id,parent_id,operation,manifest_list FROM {table}.snapshots ORDER BY committed_at DESC"
        ),
        "manifests": sample(
            f"SELECT path,partition_spec_id,added_snapshot_id,content FROM {table}.manifests"
        ),
        "files": sample(
            f"SELECT content,file_path,record_count,file_size_in_bytes,spec_id FROM {table}.files"
        ),
    }
