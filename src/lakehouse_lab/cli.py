import argparse
import os
from pathlib import Path
from .dataset import FAULTS, export
from .runtime import seed, spark_session, evidence
from .pipeline import full_load, replay
from .iceberg import inspect
from .quality import SparkQueries, evaluate
from .publication import read_manifest
from .live_cdc import setup as setup_live, sync as sync_live


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument(
        "command",
        choices=[
            "export",
            "seed",
            "ingest",
            "replay",
            "inspect",
            "quality",
            "manifest",
            "live-setup",
            "live-sync",
        ],
    )
    p.add_argument("--size", type=int, default=int(os.getenv("LAB_SIZE", "1000")))
    p.add_argument("--seed", type=int, default=int(os.getenv("LAB_SEED", "7")))
    p.add_argument("--out", type=Path, default=Path("artifacts/data"))
    p.add_argument("--fault", choices=FAULTS)
    p.add_argument("--high", type=int, default=6)
    p.add_argument("--table", default="lab.ods.orders")
    p.add_argument("--rules", type=Path, default=Path("config/lakehouse-rules.yml"))
    a = p.parse_args()
    if a.command == "export":
        export(a.out, a.size, a.seed, a.fault)
    elif a.command == "seed":
        seed(a.size, a.seed)
    elif a.command == "manifest":
        print(evidence("current-publication", read_manifest()))
    else:
        s = spark_session()
        try:
            if a.command == "ingest":
                full_load(s)
            elif a.command == "live-setup":
                setup_live(s)
            elif a.command == "live-sync":
                sync_live(s)
            elif a.command == "replay":
                replay(s, a.high, retries=2)
            elif a.command == "quality":
                results = evaluate(
                    SparkQueries(s),
                    a.rules,
                    Path(os.getenv("LAB_ARTIFACTS", "artifacts")) / "quality",
                )
                print(evidence("quality-summary", {r.rule_id: r.status for r in results}))
                if any(r.status != "PASS" and r.severity == "error" for r in results):
                    raise SystemExit(1)
            else:
                print(evidence("metadata-inspector", inspect(s, a.table)))
        finally:
            s.stop()


if __name__ == "__main__":
    main()
