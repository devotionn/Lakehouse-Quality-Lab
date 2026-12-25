"""Offline, evidence-grounded triage benchmark. Real predictions are separately attributed."""

import argparse
import hashlib
import json
import math
import time
from pathlib import Path
from typing import Any
from .runtime import evidence


def mock_provider(case: dict) -> dict:
    labels = {
        "amount_range": "invalid_fare",
        "trip_fk": "missing_reference",
        "delivery_seq": "duplicate_delivery",
    }
    return {
        "labels": [labels[case["rule"]]],
        "root_cause": labels[case["rule"]],
        "citations": case["evidence"],
        "ranking": case["evidence"],
        "tool": {"name": "inspect_samples", "dataset": case["dataset"]},
        "suggestion": "Inspect sampled rows against the failed rule.",
    }


def valid(p: dict) -> bool:
    return (
        all(
            isinstance(p.get(k), list) and all(isinstance(x, str) for x in p[k])
            for k in ("labels", "citations", "ranking")
        )
        and isinstance(p.get("tool"), dict)
        and isinstance(p.get("suggestion"), str)
    )


def evaluate(path: Path, predictions: dict | None = None, k: int = 3) -> dict[str, Any]:
    if k < 1:
        raise ValueError("k must be positive")
    payload = path.read_bytes()
    dataset = json.loads(payload)
    actual = predictions if predictions is not None else {}
    ids = [case["id"] for case in dataset["cases"]]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Invalid golden case ids")
    if predictions is not None and set(actual) != set(ids):
        raise ValueError("Prediction case ids differ from golden ids")
    tp = fp = fn = exact = schema = tools = unsupported = claims = 0
    causes = cause_correct = citation_cases = 0
    relevant_total = relevant_cited = annotated_cases = 0
    recallk = mrr = 0.0
    details = []
    for case in dataset["cases"]:
        started = time.perf_counter()
        p = mock_provider(case["input"]) if predictions is None else actual[case["id"]]
        elapsed = time.perf_counter() - started if predictions is None else None
        ok = isinstance(p, dict) and valid(p)
        if ok and "root_cause" in case:
            # Observed-report v1 has a stricter structured contract than the
            # original golden fixture. Old fixture predictions remain readable.
            allowed = {"invalid_fare", "missing_reference", "duplicate_delivery"}
            ok = (
                set(p) == {"labels", "root_cause", "citations", "ranking", "tool", "suggestion"}
                and isinstance(p["root_cause"], str)
                and p["root_cause"] in allowed
                and set(p["labels"]) <= allowed
                and set(p["tool"]) == {"name", "dataset"}
                and p["tool"]["name"] == "inspect_samples"
                and isinstance(p["tool"]["dataset"], str)
            )
        schema += ok
        predicted = set(p["labels"]) if ok else set()
        expected = set(case["labels"])
        tp += len(predicted & expected)
        fp += len(predicted - expected)
        fn += len(expected - predicted)
        exact += ok and predicted == expected
        citations = set(p["citations"]) if ok else set()
        citation_cases += bool(citations)
        bad = citations - set(case["input"]["evidence"])
        unsupported += len(bad)
        claims += len(citations)
        tools += ok and p["tool"] == case["tool"]
        if "root_cause" in case:
            causes += 1
            cause_correct += ok and p.get("root_cause") == case["root_cause"]
        hits = set(case.get("relevant", []))
        matched = citations & hits
        # Count each case independently, including invalid predictions (zero hits).
        relevant_total += len(hits)
        relevant_cited += len(matched)
        ranking = list(dict.fromkeys(p["ranking"])) if ok else []
        # Unannotated cases have no retrieval relevance ground truth.
        if hits:
            annotated_cases += 1
            recallk += len(hits & set(ranking[:k])) / len(hits)
            mrr += next((1 / i for i, doc in enumerate(ranking, 1) if doc in hits), 0)
        details.append(
            {
                "id": case["id"],
                "valid": ok,
                "citation_ids": sorted(citations),
                "relevant_ids": sorted(hits),
                "matched_relevant_ids": sorted(matched),
                "missing_relevant_ids": sorted(hits - citations),
                "relevant_hit_count": len(matched),
                "unsupported_citations": sorted(bad),
                "prediction": p,
                "latency_seconds": elapsed,
            }
        )
    n = len(details)
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    return {
        "dataset_version": dataset["version"],
        "dataset_sha256": hashlib.sha256(payload).hexdigest(),
        "provider": "fixed_mock" if predictions is None else "external_predictions",
        "k": k,
        "metrics": {
            "exact_match": exact / n,
            "precision": precision,
            "recall": recall,
            "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0,
            "schema_valid": schema / n,
            "unsupported_citation_rate": unsupported / claims if claims else None,
            "citation_coverage": citation_cases / n,
            "citation_recall_micro": relevant_cited / relevant_total if relevant_total else None,
            "retrieval_recall_at_k": recallk / annotated_cases if annotated_cases else None,
            "mrr": mrr / annotated_cases if annotated_cases else None,
            "tool_call_accuracy": tools / n,
            "root_cause_exact_match": cause_correct / causes if causes else None,
        },
        "rows": details,
        "tokens": 0 if predictions is None else None,
        "cost": 0 if predictions is None else None,
    }


def compare(current: dict, baseline: dict) -> dict:
    for key in ("dataset_sha256", "k", "provider"):
        if current[key] != baseline[key]:
            raise ValueError("Incompatible baseline: " + key)
    return {
        k: v - baseline["metrics"][k]
        for k, v in current["metrics"].items()
        if isinstance(v, (int, float))
        and isinstance(baseline["metrics"].get(k), (int, float))
        and math.isfinite(v)
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--golden", type=Path, default=Path("config/ai-golden-v1.json"))
    p.add_argument("--predictions", type=Path)
    p.add_argument("--baseline", type=Path)
    a = p.parse_args()
    result = evaluate(a.golden, json.loads(a.predictions.read_text()) if a.predictions else None)
    if a.baseline:
        result["delta"] = compare(result, json.loads(a.baseline.read_text()))
    print(evidence("ai-evaluation", result))
