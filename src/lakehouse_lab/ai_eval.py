"""Offline, evidence-grounded triage benchmark. Real predictions are separately attributed."""

import argparse
from copy import deepcopy
import hashlib
import json
import math
import time
from pathlib import Path
from typing import Any
from .runtime import evidence


RULE_LABELS = {
    "amount_range": "invalid_fare",
    "trip_fk": "missing_reference",
    "delivery_seq": "duplicate_delivery",
}


def parse_json(payload: bytes | str, context: str) -> Any:
    """Reject ambiguous JSON keys and non-finite numbers at file/model boundaries."""

    def unique_object(pairs: list[tuple[str, Any]]) -> dict:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate key {key!r}")
            result[key] = value
        return result

    def finite_float(value: str) -> float:
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("non-finite number")
        return number

    try:
        return json.loads(
            payload,
            object_pairs_hook=unique_object,
            parse_constant=finite_float,
            parse_float=finite_float,
        )
    except ValueError as exc:
        raise ValueError(f"{context}: {exc}") from exc


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _string_list(value: Any) -> bool:
    return isinstance(value, list) and all(_nonempty_string(item) for item in value)


def load_gold(path: Path, *, require_observations: bool = False) -> tuple[bytes, dict]:
    """Validate all cases before scoring or making any provider request."""
    payload = path.read_bytes()
    dataset = parse_json(payload, "Gold JSON")
    if not isinstance(dataset, dict) or not _nonempty_string(dataset.get("version")):
        raise ValueError("Gold must be an object with a nonempty version")
    cases = dataset.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("Gold cases must be a nonempty list")
    ids = set()
    for index, case in enumerate(cases):
        prefix = f"Gold case[{index}]"
        if not isinstance(case, dict) or not _nonempty_string(case.get("id")):
            raise ValueError(f"{prefix}: id must be a nonempty string")
        if case["id"] in ids:
            raise ValueError(f"{prefix}: duplicate id {case['id']!r}")
        ids.add(case["id"])
        source = case.get("input")
        if not isinstance(source, dict) or not all(
            _nonempty_string(source.get(key)) for key in ("rule", "dataset")
        ):
            raise ValueError(f"{prefix}: input must contain rule and dataset strings")
        if not _string_list(source.get("evidence")):
            raise ValueError(f"{prefix}: input.evidence must be a list of nonempty strings")
        if not _string_list(case.get("labels")):
            raise ValueError(f"{prefix}: labels must be a list of nonempty strings")
        relevant = case.get("relevant", [])
        if not _string_list(relevant):
            raise ValueError(f"{prefix}: relevant must be a list of nonempty strings")
        if not set(relevant) <= set(source["evidence"]):
            raise ValueError(f"{prefix}: relevant must be a subset of input.evidence")
        tool = case.get("tool")
        if not isinstance(tool, dict) or not all(
            _nonempty_string(tool.get(key)) for key in ("name", "dataset")
        ):
            raise ValueError(f"{prefix}: tool must contain name and dataset strings")
        if tool["dataset"] != source["dataset"]:
            raise ValueError(f"{prefix}: tool dataset must match input.dataset")
        if "root_cause" in case:
            if (
                not isinstance(case["root_cause"], str)
                or case["root_cause"] not in RULE_LABELS.values()
                or not set(case["labels"]) <= set(RULE_LABELS.values())
            ):
                raise ValueError(f"{prefix}: unsupported root_cause or labels")
            if set(tool) != {"name", "dataset"} or tool["name"] != "inspect_samples":
                raise ValueError(f"{prefix}: unsupported observed tool contract")
        if require_observations or "observations" in source:
            observations = source.get("observations")
            if not isinstance(observations, list) or not all(
                isinstance(item, dict) and _nonempty_string(item.get("id")) for item in observations
            ):
                raise ValueError(f"{prefix}: observations must be a list of identified objects")
            observation_ids = [item["id"] for item in observations]
            if len(set(observation_ids)) != len(observation_ids) or set(observation_ids) != set(
                source["evidence"]
            ):
                raise ValueError(f"{prefix}: observation IDs must match input.evidence")
    return payload, dataset


def mock_provider(case: dict) -> dict:
    if case["rule"] not in RULE_LABELS:
        raise ValueError("Gold rule has no fixed mock label: " + case["rule"])
    return {
        "labels": [RULE_LABELS[case["rule"]]],
        "root_cause": RULE_LABELS[case["rule"]],
        "citations": list(case["evidence"]),
        "ranking": list(case["evidence"]),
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
    payload, dataset = load_gold(path)
    return _evaluate_loaded(payload, dataset, predictions, k)


def _evaluate_loaded(
    payload: bytes, dataset: dict, predictions: dict | None = None, k: int = 3
) -> dict[str, Any]:
    if type(k) is not int or k < 1:
        raise ValueError("k must be a positive integer")
    if predictions is not None:
        if not isinstance(predictions, dict):
            raise ValueError("Predictions must be an object keyed by case ID")
        if set(predictions) != {case["id"] for case in dataset["cases"]}:
            raise ValueError("Prediction case ids differ from golden ids")
        # The report owns its data, including nested invalid predictions.
        actual = {case_id: deepcopy(prediction) for case_id, prediction in predictions.items()}
        try:
            json.dumps(actual, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError("Predictions must be JSON serializable and finite") from exc
    else:
        actual = {}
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
            allowed = set(RULE_LABELS.values())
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


def _finite_metric(value: Any) -> bool:
    return type(value) is int or (type(value) is float and math.isfinite(value))


def compare(current: dict, baseline: dict) -> dict:
    if not all(
        isinstance(report, dict) and isinstance(report.get("metrics"), dict)
        for report in (current, baseline)
    ):
        raise ValueError("Incompatible baseline: expected report objects with metrics")
    for key in ("dataset_sha256", "k", "provider"):
        if key not in current or key not in baseline or current[key] != baseline[key]:
            raise ValueError("Incompatible baseline: " + key)
    delta = {}
    for key, value in current["metrics"].items():
        previous = baseline["metrics"].get(key)
        if _finite_metric(value) and _finite_metric(previous):
            try:
                difference = value - previous
            except OverflowError:
                continue
            if _finite_metric(difference):
                delta[key] = difference
    return delta


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--golden", type=Path, default=Path("config/ai-golden-v1.json"))
    p.add_argument("--predictions", type=Path)
    p.add_argument("--baseline", type=Path)
    a = p.parse_args()
    try:
        predictions = None
        if a.predictions is not None:
            predictions = parse_json(a.predictions.read_bytes(), "Predictions JSON")
            if not isinstance(predictions, dict):
                raise ValueError("Predictions file must contain an object keyed by case ID")
        result = evaluate(a.golden, predictions)
        if a.baseline is not None:
            result["delta"] = compare(result, parse_json(a.baseline.read_bytes(), "Baseline JSON"))
    except (ValueError, OSError) as exc:
        p.error(str(exc))
    print(evidence("ai-evaluation", result))
