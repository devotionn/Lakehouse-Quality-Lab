"""AI-01: final citation completeness is independent of ranking and validity."""

from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from lakehouse_lab.ai_eval import compare, evaluate, mock_provider

pytestmark = [pytest.mark.unit, pytest.mark.regression]
DATA = Path("config/ai-golden-v1.json")
EVIDENCE = Path("evidence/citation-recall")
REDUCED = {"case-01": ["rule-fare"], "case-02": ["fk-trip"], "case-03": ["offset-1"]}


@pytest.fixture
def predictions():
    return {c["id"]: mock_provider(c["input"]) for c in json.loads(DATA.read_text())["cases"]}


def test_historical_counterexample(predictions):
    full = evaluate(DATA, deepcopy(predictions))
    for case_id, citations in REDUCED.items():
        predictions[case_id]["citations"] = citations
    reduced = evaluate(DATA, predictions)
    assert full["metrics"]["citation_recall_micro"] == 1.0
    assert reduced["metrics"]["citation_recall_micro"] == 0.25
    for name, result in [("before-full", full), ("before-reduced", reduced)]:
        old = json.loads((EVIDENCE / f"{name}.json").read_text())
        assert result["dataset_sha256"] == old["dataset_sha256"]
        assert {k: result["metrics"][k] for k in old["metrics"]} == old["metrics"]
        assert [r["prediction"] for r in result["rows"]] == [r["prediction"] for r in old["rows"]]
        assert compare(result, old) == dict.fromkeys(
            old["metrics"].keys() - {"root_cause_exact_match"}, 0.0
        )
    assert reduced["metrics"]["citation_coverage"] == 1
    assert reduced["metrics"]["unsupported_citation_rate"] == 0
    assert compare(reduced, full)["citation_recall_micro"] == -0.75
    assert [r["relevant_hit_count"] for r in reduced["rows"]] == [0, 0, 1]
    assert [r["missing_relevant_ids"] for r in reduced["rows"]] == [
        ["row-7"],
        ["row-3"],
        ["offset-2"],
    ]
    assert [r["matched_relevant_ids"] for r in reduced["rows"]] == [[], [], ["offset-1"]]


@pytest.mark.parametrize(
    "citations,expected,coverage,unsupported,matched,missing,bad",
    [
        (["row-7", "rule-fare"], 1, 1, 0, ["row-7"], [], []),
        ([], 0.75, 2 / 3, 0, [], ["row-7"], []),
        (["rule-fare"], 0.75, 1, 0, [], ["row-7"], []),
        (["invented", "invented"], 0.75, 1, 1 / 5, [], ["row-7"], ["invented"]),
        (["row-7", "row-7", "rule-fare"], 1, 1, 0, ["row-7"], [], []),
        (["rule-fare", "row-7"], 1, 1, 0, ["row-7"], [], []),
    ],
)
def test_citation_diagnostics(
    predictions, citations, expected, coverage, unsupported, matched, missing, bad
):
    predictions["case-01"]["citations"] = citations
    result = evaluate(DATA, predictions)
    metrics = result["metrics"]
    assert metrics["citation_recall_micro"] == expected
    assert metrics["citation_coverage"] == coverage
    assert metrics["unsupported_citation_rate"] == unsupported
    assert metrics["retrieval_recall_at_k"] == metrics["mrr"] == 1
    row = result["rows"][0]
    assert row["citation_ids"] == sorted(set(citations))
    assert row["relevant_ids"] == ["row-7"]
    assert row["matched_relevant_ids"] == matched
    assert row["missing_relevant_ids"] == missing
    assert row["unsupported_citations"] == bad
    assert row["relevant_hit_count"] == len(matched)


def test_ranking_wrong_citations_correct(predictions):
    predictions["case-01"]["ranking"] = ["rule-fare"]
    result = evaluate(DATA, predictions)["metrics"]
    assert result["citation_recall_micro"] == 1
    assert result["retrieval_recall_at_k"] == pytest.approx(2 / 3)
    assert result["mrr"] == pytest.approx(2 / 3)


def test_all_citations_empty(predictions):
    for prediction in predictions.values():
        prediction["citations"] = []
    metrics = evaluate(DATA, predictions)["metrics"]
    assert metrics["citation_recall_micro"] == metrics["citation_coverage"] == 0
    assert metrics["unsupported_citation_rate"] is None


@pytest.mark.parametrize("invalid", [None, [], {"citations": ["row-7"]}])
def test_invalid_prediction_still_in_denominator(predictions, invalid):
    predictions["case-01"] = invalid
    result = evaluate(DATA, predictions)
    assert result["metrics"]["citation_recall_micro"] == 0.75
    assert result["metrics"]["schema_valid"] == pytest.approx(2 / 3)
    assert result["rows"][0]["missing_relevant_ids"] == ["row-7"]
    assert result["rows"][0]["citation_ids"] == []


def test_missing_prediction_cannot_drop_case(predictions):
    del predictions["case-01"]
    with pytest.raises(ValueError, match="Prediction case ids"):
        evaluate(DATA, predictions)


def test_cross_case_ids_and_empty_annotations(tmp_path, predictions):
    dataset = json.loads(DATA.read_text())
    cases = dataset["cases"]
    cases[0]["relevant"] = ["row-7", "row-7"]
    cases[1]["relevant"] = ["row-7"]
    cases[1]["input"]["evidence"].append("row-7")
    cases[2]["relevant"] = []
    path = tmp_path / "gold.json"
    path.write_text(json.dumps(dataset))
    result = evaluate(path, predictions)
    assert result["metrics"]["citation_recall_micro"] == 0.5
    assert [r["relevant_hit_count"] for r in result["rows"]] == [1, 0, 0]
    assert result["metrics"]["retrieval_recall_at_k"] == result["metrics"]["mrr"] == 0.5
    for case in cases:
        case.pop("relevant")
    path.write_text(json.dumps(dataset))
    result = evaluate(path, predictions)
    assert result["metrics"]["citation_recall_micro"] is None
    assert result["metrics"]["retrieval_recall_at_k"] is None
    assert result["metrics"]["mrr"] is None
    assert (
        json.loads(json.dumps(result, allow_nan=False))["metrics"]["citation_recall_micro"] is None
    )


def test_cli_json_and_historical_baseline(tmp_path, predictions):
    for case_id, citations in REDUCED.items():
        predictions[case_id]["citations"] = citations
    path = tmp_path / "predictions.json"
    path.write_text(json.dumps(predictions))
    baseline = EVIDENCE / "before-full.json"
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "lakehouse_lab.ai_eval",
            "--predictions",
            str(path),
            "--baseline",
            str(baseline),
        ],
        env={**os.environ, "PYTHONPATH": "src", "LAB_ARTIFACTS": str(tmp_path)},
        capture_output=True,
        text=True,
        check=True,
    )
    result = json.loads(Path(proc.stdout.strip()).read_text())
    assert result["metrics"]["citation_recall_micro"] == 0.25
    assert "citation_recall_micro" not in result["delta"]
    assert result["delta"]["citation_coverage"] == 0
