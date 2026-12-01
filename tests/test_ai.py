import json
from pathlib import Path
import pytest
from lakehouse_lab.ai_eval import compare, evaluate, mock_provider

pytestmark = [pytest.mark.unit, pytest.mark.regression]
DATA = Path("config/ai-golden-v1.json")


def test_mock_baseline():
    r = evaluate(DATA)
    assert r["provider"] == "fixed_mock" and r["metrics"]["f1"] == 1
    assert r["metrics"]["unsupported_citation_rate"] == 0
    assert r["tokens"] == r["cost"] == 0


def test_bad_predictions():
    cases = json.loads(DATA.read_text())["cases"]
    preds = {c["id"]: mock_provider(c["input"]) for c in cases}
    baseline = evaluate(DATA, preds)
    preds["case-01"].update(labels=["other"], citations=["invented"], ranking=["miss"], tool={})
    preds["case-02"] = {"malformed": "payload"}
    r = evaluate(DATA, preds)
    assert r["metrics"]["schema_valid"] == pytest.approx(2 / 3)
    assert r["metrics"]["exact_match"] == pytest.approx(1 / 3)
    assert r["metrics"]["unsupported_citation_rate"] > 0
    assert compare(r, baseline)["f1"] < 0
    assert r["tokens"] is None
    with pytest.raises(ValueError):
        compare(r, evaluate(DATA))
