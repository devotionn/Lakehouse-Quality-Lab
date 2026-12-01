"""Optional Paimon filesystem catalog in an isolated Spark invocation."""

import json
import os
from pathlib import Path
from typing import Any
from .runtime import ROOT


def session(warehouse: Path) -> Any:
    from pyspark.sql import SparkSession

    manifest = json.loads((ROOT / "config/paimon-jars.json").read_text())
    jar = (
        Path(os.getenv("LAB_JARS", str(ROOT / ".cache/jars")))
        / manifest[0]["url"].rsplit("/", 1)[-1]
    )
    if not jar.exists():
        raise RuntimeError("Run make paimon to fetch the separate runtime")
    return (
        SparkSession.builder.master("local[2]")
        .appName("Paimon Quality Lab")
        .config("spark.jars", str(jar))
        .config("spark.sql.catalog.pm", "org.apache.paimon.spark.SparkCatalog")
        .config("spark.sql.catalog.pm.warehouse", warehouse.resolve().as_uri())
        .config(
            "spark.sql.extensions",
            "org.apache.paimon.spark.extensions.PaimonSparkSessionExtensions",
        )
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
