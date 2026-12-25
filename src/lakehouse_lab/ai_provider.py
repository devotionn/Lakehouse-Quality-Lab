"""Configurable chat-completions evaluator for synthetic, actually executed DQ reports."""

import argparse
from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlparse
from typing import Any

import httpx

from .ai_eval import evaluate, compare, load_gold, _evaluate_loaded, parse_json
from .dataset import ENTITIES, injected
from .quality import SqliteQueries, evaluate as validate
from .runtime import ROOT, evidence


CASES = [
    ("amount", "amount_range", "invalid_fare"),
    ("foreign_key", "trip_fk", "missing_reference"),
    ("duplicate_cdc", "delivery_seq", "duplicate_delivery"),
]
LABELS = [case[2] for case in CASES]
TRIAGE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "labels": {"type": "array", "items": {"type": "string", "enum": LABELS}},
        "root_cause": {"type": "string", "enum": LABELS},
        "citations": {"type": "array", "items": {"type": "string"}},
        "ranking": {"type": "array", "items": {"type": "string"}},
        "tool": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "name": {"type": "string", "enum": ["inspect_samples"]},
                "dataset": {"type": "string"},
            },
            "required": ["name", "dataset"],
        },
        "suggestion": {"type": "string"},
    },
    "required": ["labels", "root_cause", "citations", "ranking", "tool", "suggestion"],
}


def build_gold(output: Path) -> Path:
    cases = []
    with TemporaryDirectory() as temp:
        for fault, rule_id, label in CASES:
            with sqlite3.connect(":memory:") as conn:
                for name, ddl in ENTITIES.items():
                    keys = [col.split()[0] for col in ddl.split(", ")]
                    conn.execute(f"CREATE TABLE {name} ({','.join(keys)})")
                    conn.executemany(
                        f"INSERT INTO {name} VALUES ({','.join('?' for _ in keys)})",
                        (tuple(r.values()) for r in injected(name, 20, 7, fault)),
                    )
                results = validate(
                    SqliteQueries(conn), ROOT / "config/fixture-rules.yml", Path(temp)
                )
            actual = next(r for r in results if r.rule_id == rule_id)
            if (
                actual.status != "FAIL"
                or not actual.mismatch_count
                or not actual.sampled_mismatches
            ):
                raise AssertionError(f"Expected a detected injected fault: {fault}")
            rule_evidence = f"{rule_id}:count"
            samples = [f"{rule_id}:sample:{i}" for i in range(len(actual.sampled_mismatches))]
            observations = [
                {
                    "id": rule_evidence,
                    "mismatch_count": actual.mismatch_count,
                    "status": actual.status,
                }
            ]
            observations.extend(
                {"id": key, "row": row}
                for key, row in zip(samples, actual.sampled_mismatches, strict=True)
            )
            cases.append(
                {
                    "id": fault,
                    "input": {
                        "rule": rule_id,
                        "dataset": actual.dataset,
                        "evidence": [rule_evidence, *samples],
                        "observations": observations,
                    },
                    "labels": [label],
                    "root_cause": label,
                    "relevant": samples,
                    "tool": {"name": "inspect_samples", "dataset": actual.dataset},
                }
            )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(
            {"version": "synthetic-dq-observations-v1", "cases": cases}, sort_keys=True, indent=2
        )
        + "\n"
    )
    return output


class ChatProvider:
    def __init__(
        self,
        base: str,
        model: str,
        key: str,
        *,
        client: httpx.Client | None = None,
        schema_mode: bool = True,
    ):
        url = urlparse(base)
        if url.scheme != "https" and not (
            url.scheme == "http" and url.hostname in {"127.0.0.1", "localhost", "::1"}
        ):
            raise ValueError("Model endpoint must use HTTPS or a loopback HTTP address")
        if not model or not key or url.username or url.password or url.query or url.fragment:
            raise ValueError("Model and credential configuration required")
        self.endpoint = base.rstrip("/") + "/chat/completions"
        self.model = model
        self.key = key
        self.schema_mode = schema_mode
        self.client = client or httpx.Client(
            timeout=httpx.Timeout(90, connect=10),
            trust_env=url.hostname not in {"127.0.0.1", "localhost", "::1"},
        )
        self.owned = client is None

    def close(self):
        if self.owned:
            self.client.close()

    def predict(self, case: dict) -> tuple[Any, dict]:
        prompt = (
            "Classify the supplied synthetic data-quality report using one of "
            "invalid_fare, missing_reference, duplicate_delivery. Return JSON with labels (list), "
            "root_cause (one label), citations and ranking (lists of supplied observation IDs), "
            "tool (name inspect_samples, dataset from input), suggestion (string). "
            "Never invent an observation. Rank relevant sampled rows first."
        )
        if self.schema_mode:
            prompt = (
                "You are triaging a synthetic data quality report. "
                "Choose exactly one label: invalid_fare for a negative fare; "
                "missing_reference for a missing referenced trip; duplicate_delivery for a repeated CDC offset. "
                "Use the same label in labels and root_cause. Cite actual observation IDs; put sampled row IDs first "
                "in ranking. Set tool to an object with name inspect_samples and dataset exactly equal to input.dataset. "
                "Give one concrete investigation suggestion. Return the JSON object."
            )
        shape = (
            {
                "type": "json_schema",
                "json_schema": {"name": "quality_triage", "strict": True, "schema": TRIAGE_SCHEMA},
            }
            if self.schema_mode
            else {"type": "json_object"}
        )
        started = time.monotonic()
        response = self.client.post(
            self.endpoint,
            headers={"Authorization": "Bearer " + self.key},
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": json.dumps(case)},
                ],
                "response_format": shape,
                "max_tokens": 600,
            },
        )
        response.raise_for_status()
        payload = parse_json(response.content, "Model response JSON")
        try:
            content = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError("Invalid model response envelope") from exc
        try:
            prediction = parse_json(content, "Model prediction JSON")
        except (ValueError, TypeError):
            prediction = {"invalid_json": True}
        usage = payload.get("usage")
        if not isinstance(usage, dict):
            usage = {}

        def token_count(key: str) -> int | None:
            value = usage.get(key)
            return value if type(value) is int and value >= 0 else None

        model = payload.get("model")
        return prediction, {
            "latency_seconds": time.monotonic() - started,
            "model": model if isinstance(model, str) else self.model,
            "input_tokens": token_count("prompt_tokens"),
            "output_tokens": token_count("completion_tokens"),
        }


def evaluate_provider(
    path: Path,
    provider: ChatProvider,
    price_in: Decimal | None = None,
    price_out: Decimal | None = None,
) -> dict:
    for price in (price_in, price_out):
        if price is not None and (not price.is_finite() or price < 0):
            raise ValueError("Prices must be finite and nonnegative")
    payload, dataset = load_gold(path, require_observations=True)
    predictions = {}
    timings = {}
    for case in dataset["cases"]:
        prediction, stats = provider.predict(deepcopy(case["input"]))
        predictions[case["id"]] = deepcopy(prediction)
        timings[case["id"]] = deepcopy(stats)
    result = _evaluate_loaded(payload, dataset, predictions)
    result["provider"] = "real_chat_completions"
    result["requested_model"] = provider.model
    result["prompt_version"] = "v2_schema" if provider.schema_mode else "v1_json_object"
    inputs = {case["id"]: case["input"] for case in dataset["cases"]}
    for row in result["rows"]:
        row.update(timings[row["id"]])
        source = inputs[row["id"]]
        prediction = row["prediction"]
        # Only dispatch an approved read-only inspection of this fixture.
        tool = prediction.get("tool") if isinstance(prediction, dict) else None
        if tool == {"name": "inspect_samples", "dataset": source["dataset"]}:
            row["tool_execution"] = {
                "status": "executed",
                "rows": [x for x in source["observations"] if "row" in x],
            }
        else:
            row["tool_execution"] = {"status": "rejected"}
    result["metrics"]["tool_execution_success"] = sum(
        row["tool_execution"]["status"] == "executed" for row in result["rows"]
    ) / len(result["rows"])
    fully_counted = all(
        all(type(row[key]) is int and row[key] >= 0 for key in ("input_tokens", "output_tokens"))
        for row in timings.values()
    )
    result["tokens"] = (
        sum(row["input_tokens"] + row["output_tokens"] for row in timings.values())
        if fully_counted
        else None
    )
    result["cost"] = None
    if fully_counted and price_in is not None and price_out is not None:
        result["cost"] = str(
            sum(
                Decimal(row["input_tokens"]) * price_in + Decimal(row["output_tokens"]) * price_out
                for row in timings.values()
            )
            / Decimal(1000000)
        )
    result["cost_basis"] = "configured price per million tokens; unknown if no price or usage"
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--real", action="store_true")
    p.add_argument("--baseline", type=Path)
    args = p.parse_args()
    path = build_gold(Path("artifacts/ai-observed-gold.json"))
    if args.real:
        provider = ChatProvider(
            os.environ["LAB_AI_API_BASE"],
            os.environ["LAB_AI_MODEL"],
            os.environ["LAB_AI_API_KEY"],
            schema_mode=os.getenv("LAB_AI_STRUCTURED_MODE", "schema") == "schema",
        )

        def configured_price(key: str) -> Decimal | None:
            value = os.getenv(key)
            return Decimal(value) if value else None

        try:
            result = evaluate_provider(
                path,
                provider,
                configured_price("LAB_AI_INPUT_PRICE"),
                configured_price("LAB_AI_OUTPUT_PRICE"),
            )
        finally:
            provider.close()
    else:
        result = evaluate(path)
    if args.baseline:
        result["delta"] = compare(result, parse_json(args.baseline.read_bytes(), "Baseline JSON"))
    print(evidence("ai-observed-evaluation", result))


if __name__ == "__main__":
    main()
