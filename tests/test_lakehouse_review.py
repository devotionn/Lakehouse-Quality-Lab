"""Independent regression tests for Lakehouse-Quality-Lab #3, eb1e4ac.
From repository root with dependencies: PYTHONPATH=src .venv/bin/python -m pytest -q /path/to/test_lakehouse_review.py
Acceptance tests. Failures at reviewed HEAD are intentional findings.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import pytest
from lakehouse_lab.ai_eval import evaluate, mock_provider

pytestmark = [pytest.mark.unit, pytest.mark.regression]

GOLD = Path("config/ai-golden-v1.json")


def inputs():
    return {c["id"]: mock_provider(c["input"]) for c in json.loads(GOLD.read_text())["cases"]}


def test_null_file_is_not_a_mock_request(tmp_path):
    path = tmp_path / "predictions.json"
    path.write_text("null")
    proc = subprocess.run(
        [sys.executable, "-m", "lakehouse_lab.ai_eval", "--predictions", str(path)],
        env={**os.environ, "PYTHONPATH": "src", "LAB_ARTIFACTS": str(tmp_path)},
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0, "Explicit JSON null was silently evaluated with fixed_mock"
    assert not (tmp_path / "ai-evaluation.json").exists()


def test_report_is_a_snapshot():
    p = inputs()
    report = evaluate(GOLD, p)
    snapshot = json.loads(json.dumps(report))
    p["case-01"]["citations"] = ["rule-fare"]
    assert report == snapshot, "Caller mutation altered historical prediction"


def test_weighted_case_local_recall(tmp_path):
    data = json.loads(GOLD.read_text())
    p = inputs()
    for case, relevant, cited in zip(
        data["cases"],
        [["a"], ["b", "c", "d", "e"], []],
        [["a", "a"], ["a", "b"], ["a"]],
        strict=True,
    ):
        case["input"]["evidence"] = list("abcde")
        case["relevant"] = relevant
        p[case["id"]]["citations"] = cited
        p[case["id"]]["ranking"] = []
    path = tmp_path / "gold.json"
    path.write_text(json.dumps(data))
    metrics = evaluate(path, p)["metrics"]
    assert metrics["citation_recall_micro"] == 2 / 5
    assert metrics["retrieval_recall_at_k"] == 0


def test_no_annotations_is_null(tmp_path):
    data = json.loads(GOLD.read_text())
    for case in data["cases"]:
        case.pop("relevant")
    path = tmp_path / "gold.json"
    path.write_text(json.dumps(data))
    result = evaluate(path, inputs())
    assert (
        json.loads(json.dumps(result, allow_nan=False))["metrics"]["citation_recall_micro"] is None
    )
