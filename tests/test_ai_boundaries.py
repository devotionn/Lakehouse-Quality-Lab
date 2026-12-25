"""Evaluation inputs fail closed; observations and reports are isolated snapshots."""

from copy import deepcopy
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import httpx
import pytest

from lakehouse_lab.ai_eval import compare, evaluate, mock_provider
from lakehouse_lab.ai_provider import build_gold, ChatProvider, evaluate_provider

pytestmark = [pytest.mark.unit, pytest.mark.regression]
GOLD = Path("config/ai-golden-v1.json")


def gold():
    return json.loads(GOLD.read_text())


def predictions():
    return {c["id"]: mock_provider(c["input"]) for c in gold()["cases"]}


def write_gold(tmp_path, data):
    path = tmp_path / "gold.json"
    path.write_text(json.dumps(data))
    return path


@pytest.mark.parametrize(
    "contents",
    [
        "null",
        "[]",
        "true",
        "42",
        '"case-01"',
        "{}",
        "{",
        '{"case-01": {}, "case-01": null}',
        '{"case-01": NaN}',
        '{"case-01": 1e400}',
    ],
)
def test_explicit_bad_prediction_file_fails_closed(tmp_path, contents):
    path = tmp_path / "predictions.json"
    path.write_text(contents)
    proc = subprocess.run(
        [sys.executable, "-m", "lakehouse_lab.ai_eval", "--predictions", str(path)],
        env={**os.environ, "PYTHONPATH": "src", "LAB_ARTIFACTS": str(tmp_path)},
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
    assert not (tmp_path / "ai-evaluation.json").exists()


def test_omitted_predictions_still_mock_and_case_null_is_failure(tmp_path):
    proc = subprocess.run(
        [sys.executable, "-m", "lakehouse_lab.ai_eval"],
        env={**os.environ, "PYTHONPATH": "src", "LAB_ARTIFACTS": str(tmp_path)},
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(Path(proc.stdout.strip()).read_text())["provider"] == "fixed_mock"
    preds = predictions()
    preds["case-01"] = None
    result = evaluate(GOLD, preds)
    assert result["provider"] == "external_predictions"
    assert result["metrics"]["schema_valid"] == pytest.approx(2 / 3)
    assert result["metrics"]["citation_recall_micro"] == 0.75


@pytest.mark.parametrize("bad", [[], True, 42, "case-01", ["case-01", "case-02", "case-03"]])
def test_api_rejects_bad_prediction_container(bad):
    with pytest.raises(ValueError, match="Prediction"):
        evaluate(GOLD, bad)


@pytest.mark.parametrize("k", [0, -1, True, 1.5, "3"])
def test_k_must_be_positive_integer(k):
    with pytest.raises(ValueError, match="k must"):
        evaluate(GOLD, k=k)


def test_snapshot_nested_and_bidirectional():
    preds = predictions()
    preds["case-01"]["extra"] = {"nested": ["original"]}
    report = evaluate(GOLD, preds)
    expected = deepcopy(report)
    preds["case-01"]["tool"]["dataset"] = "changed"
    preds["case-01"]["extra"]["nested"].append("changed")
    preds["case-01"]["citations"].clear()
    assert report == expected
    report["rows"][1]["prediction"]["ranking"].clear()
    assert preds["case-02"]["ranking"] == ["row-3", "fk-trip"]


def test_mock_ranking_and_citations_not_aliased():
    source = gold()["cases"][0]["input"]
    p = mock_provider(source)
    p["citations"].clear()
    assert source["evidence"] == p["ranking"] == ["row-7", "rule-fare"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("relevant", "row-7"),
        ("relevant", None),
        ("relevant", [1]),
        ("relevant", ["not-in-evidence"]),
        ("relevant", [""]),
        ("labels", "invalid_fare"),
        ("labels", [1]),
        ("id", ""),
        ("id", 1),
        ("input", []),
        ("tool", []),
        ("tool", {"name": "inspect_samples"}),
        ("root_cause", []),
    ],
)
def test_gold_case_contract(tmp_path, field, value):
    data = gold()
    data["cases"][0][field] = value
    with pytest.raises(ValueError, match="Gold"):
        evaluate(write_gold(tmp_path, data))


@pytest.mark.parametrize(
    "field,value",
    [
        ("evidence", "row-7"),
        ("evidence", None),
        ("evidence", [1]),
        ("evidence", [""]),
        ("rule", None),
        ("dataset", 7),
    ],
)
def test_gold_input_contract(tmp_path, field, value):
    data = gold()
    data["cases"][0]["input"][field] = value
    with pytest.raises(ValueError, match="Gold"):
        evaluate(write_gold(tmp_path, data))


@pytest.mark.parametrize(
    "data",
    [
        None,
        [],
        {},
        {"version": "v1", "cases": []},
        {"version": 1, "cases": [{}]},
        {"version": "v1", "cases": {}},
    ],
)
def test_gold_envelope(tmp_path, data):
    with pytest.raises(ValueError, match="Gold"):
        evaluate(write_gold(tmp_path, data))


def test_gold_duplicate_case_id(tmp_path):
    data = gold()
    data["cases"][1]["id"] = data["cases"][0]["id"]
    with pytest.raises(ValueError, match="Gold"):
        evaluate(write_gold(tmp_path, data))


@pytest.mark.parametrize(
    "contents", ['{"version":"v1","version":"v2","cases":[]}', '{"version":"v1","cases":NaN}']
)
def test_gold_json_ambiguity(tmp_path, contents):
    path = tmp_path / "gold.json"
    path.write_text(contents)
    with pytest.raises(ValueError, match="Gold"):
        evaluate(path)


def test_compare_nonfinite_or_boolean_baselines():
    current = evaluate(GOLD, predictions())
    baseline = deepcopy(current)
    baseline["metrics"]["f1"] = float("nan")
    baseline["metrics"]["recall"] = float("inf")
    baseline["metrics"]["precision"] = True
    delta = compare(current, baseline)
    assert not {"f1", "recall", "precision"} & delta.keys()
    json.dumps(delta, allow_nan=False)
    assert delta["citation_recall_micro"] == 0


def test_provider_validates_all_gold_before_http(tmp_path):
    path = build_gold(tmp_path / "gold.json")
    data = json.loads(path.read_text())
    data["cases"][-1]["relevant"] = ["not-in-evidence"]
    path.write_text(json.dumps(data))
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(500)

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        provider = ChatProvider("http://localhost/v1", "test-model", "synthetic", client=client)
        with pytest.raises(ValueError, match="Gold"):
            evaluate_provider(path, provider)
    assert requests == []


def test_provider_uses_one_gold_snapshot_and_copies_shared_results(tmp_path, monkeypatch):
    path = build_gold(tmp_path / "gold.json")
    expected_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    shared = {}
    stats = {}

    def predict(case):
        shared.clear()
        shared.update(mock_provider(case))
        stats.clear()
        stats.update(
            {"input_tokens": 1, "output_tokens": 2, "model": "test-model", "latency_seconds": 0.1}
        )
        # Even if the source is replaced after preflight, scores and SHA use the original.
        path.write_text("null")
        return shared, stats

    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(500))) as client:
        provider = ChatProvider("http://localhost/v1", "test-model", "synthetic", client=client)
        monkeypatch.setattr(provider, "predict", predict)
        result = evaluate_provider(path, provider)
    assert result["dataset_sha256"] == expected_hash
    assert result["metrics"]["citation_recall_micro"] == 1
    assert result["metrics"]["root_cause_exact_match"] == 1
    assert result["tokens"] == 9
    assert [r["prediction"]["root_cause"] for r in result["rows"]] == [
        "invalid_fare",
        "missing_reference",
        "duplicate_delivery",
    ]
    shared.clear()
    stats.clear()
    assert result["rows"][0]["prediction"]["root_cause"] == "invalid_fare"


def test_rejected_cli_does_not_overwrite_existing_report(tmp_path):
    output = tmp_path / "ai-evaluation.json"
    output.write_text('{"previous":true}')
    path = tmp_path / "predictions.json"
    path.write_text("null")
    proc = subprocess.run(
        [sys.executable, "-m", "lakehouse_lab.ai_eval", "--predictions", str(path)],
        env={**os.environ, "PYTHONPATH": "src", "LAB_ARTIFACTS": str(tmp_path)},
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 2
    assert "Predictions file must contain an object" in proc.stderr
    assert output.read_text() == '{"previous":true}'


def test_duplicate_complete_prediction_map_rejected(tmp_path):
    preds = json.dumps(predictions())
    path = tmp_path / "predictions.json"
    path.write_text(preds[:-1] + ', "case-01": null}')
    proc = subprocess.run(
        [sys.executable, "-m", "lakehouse_lab.ai_eval", "--predictions", str(path)],
        env={**os.environ, "PYTHONPATH": "src", "LAB_ARTIFACTS": str(tmp_path)},
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 2
    assert "duplicate key" in proc.stderr
    assert not (tmp_path / "ai-evaluation.json").exists()


@pytest.mark.parametrize("value", [float("nan"), float("inf"), {1, 2}])
def test_non_json_api_prediction_rejected(value):
    preds = predictions()
    preds["case-01"]["extra"] = value
    with pytest.raises(ValueError, match="JSON serializable and finite"):
        evaluate(GOLD, preds)


@pytest.mark.parametrize("mode", ["absent", "duplicate", "unknown", "missing", "not-objects"])
def test_provider_observation_preflight(tmp_path, mode):
    path = build_gold(tmp_path / "gold.json")
    data = json.loads(path.read_text())
    source = data["cases"][-1]["input"]
    if mode == "absent":
        del source["observations"]
    elif mode == "duplicate":
        source["observations"].append(source["observations"][0])
    elif mode == "unknown":
        source["observations"][0]["id"] = "unknown"
    elif mode == "missing":
        source["observations"].pop()
    else:
        source["observations"] = ["invalid"]
    path.write_text(json.dumps(data))
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(500)

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        provider = ChatProvider("http://localhost/v1", "test-model", "synthetic", client=client)
        with pytest.raises(ValueError, match="Gold"):
            evaluate_provider(path, provider)
    assert requests == []


@pytest.mark.parametrize(
    "content", ["null", '{"labels": [], "labels": ["invalid_fare"]}', '{"x": NaN}', '{"x": 1e400}']
)
def test_provider_malformed_model_content_preserves_denominator(tmp_path, content):
    path = build_gold(tmp_path / "gold.json")

    def handle(_):
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 2},
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        provider = ChatProvider("http://localhost/v1", "test-model", "synthetic", client=client)
        result = evaluate_provider(path, provider)
    assert result["provider"] == "real_chat_completions"
    assert result["metrics"]["schema_valid"] == 0
    assert result["metrics"]["citation_recall_micro"] == 0
    assert len(result["rows"]) == 3
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("bad_count", [-1, True, "3"])
def test_provider_invalid_usage_is_unknown(tmp_path, bad_count):
    path = build_gold(tmp_path / "gold.json")

    def handle(request):
        source = json.loads(json.loads(request.content)["messages"][1]["content"])
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps(mock_provider(source))}}],
                "usage": {"prompt_tokens": bad_count, "completion_tokens": 2},
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        provider = ChatProvider("http://localhost/v1", "test-model", "synthetic", client=client)
        result = evaluate_provider(path, provider, Decimal("1"), Decimal("1"))
    assert result["tokens"] is None
    assert result["cost"] is None
    assert all(r["input_tokens"] is None for r in result["rows"])
    assert result["metrics"]["citation_recall_micro"] == 1


def test_gold_tool_dataset_mismatch(tmp_path):
    data = gold()
    data["cases"][0]["tool"]["dataset"] = "wrong_dataset"
    with pytest.raises(ValueError, match="Gold"):
        evaluate(write_gold(tmp_path, data))


@pytest.mark.parametrize(
    "tool",
    [
        {"name": "unknown", "dataset": "orders"},
        {"name": "inspect_samples", "dataset": "orders", "extra": 1},
    ],
)
def test_gold_observed_tool_contract(tmp_path, tool):
    path = build_gold(tmp_path / "gold.json")
    data = json.loads(path.read_text())
    data["cases"][0]["tool"] = tool
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Gold"):
        evaluate(path)


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_historical_real_provider_replay(tmp_path, monkeypatch, version):
    archive = Path("evidence")
    old = json.loads((archive / f"ai-real-{version}.json").read_text())["observation"]
    gold = json.loads((archive / "ai-observed-gold.json").read_text())["observation"]
    path = tmp_path / "historical-gold.json"
    path.write_text(json.dumps(gold, sort_keys=True, indent=2) + "\n")
    rows = {r["id"]: r for r in old["rows"]}
    by_rule = {c["input"]["rule"]: rows[c["id"]] for c in gold["cases"]}

    def predict(case):
        row = by_rule[case["rule"]]
        return row["prediction"], {
            key: row[key] for key in ("input_tokens", "output_tokens", "model", "latency_seconds")
        }

    with httpx.Client(
        transport=httpx.MockTransport(lambda _: pytest.fail("No HTTP allowed"))
    ) as client:
        provider = ChatProvider(
            "http://localhost/v1",
            old["requested_model"],
            "synthetic",
            client=client,
            schema_mode=version == "v2",
        )
        monkeypatch.setattr(provider, "predict", predict)
        result = evaluate_provider(path, provider, Decimal("0"), Decimal("0"))
    assert result["dataset_sha256"] == old["dataset_sha256"]
    assert {k: result["metrics"][k] for k in old["metrics"]} == old["metrics"]
    assert result["tokens"] == old["tokens"]
    assert Decimal(result["cost"]) == Decimal(str(old["cost"]))
    assert result["metrics"]["citation_recall_micro"] == 0
