import json
from decimal import Decimal
import httpx
import pytest
from lakehouse_lab.ai_provider import build_gold, ChatProvider, evaluate_provider
from lakehouse_lab.ai_eval import mock_provider, evaluate

pytestmark = pytest.mark.unit


def test_gold_from_executed_reports(tmp_path):
    a = build_gold(tmp_path / "first.json")
    b = build_gold(tmp_path / "second.json")
    assert a.read_bytes() == b.read_bytes()
    gold = json.loads(a.read_text())
    assert all(c["input"]["observations"][0]["status"] == "FAIL" for c in gold["cases"])
    metrics = evaluate(a)["metrics"]
    assert metrics["root_cause_exact_match"] == 1
    assert metrics["citation_recall_micro"] == 1
    assert [c["relevant"] for c in gold["cases"]] == [
        ["amount_range:sample:0"],
        ["trip_fk:sample:0"],
        ["delivery_seq:sample:0"],
    ]


@pytest.mark.parametrize("summary_only", [False, True])
def test_provider_contract_and_token_accounting(tmp_path, summary_only):
    gold = build_gold(tmp_path / "gold.json")

    def handle(request):
        assert request.url.path == "/v1/chat/completions"
        body = json.loads(request.content)
        case = json.loads(body["messages"][1]["content"])
        prediction = mock_provider(case)
        if summary_only:
            prediction["citations"] = [case["rule"] + ":count"]
        return httpx.Response(
            200,
            json={
                "model": "test-model-version",
                "choices": [{"message": {"content": json.dumps(prediction)}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 25},
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        provider = ChatProvider("http://localhost/v1", "test-model", "synthetic", client=http)
        result = evaluate_provider(gold, provider, Decimal("2"), Decimal("4"))
    assert result["metrics"]["root_cause_exact_match"] == 1
    assert result["metrics"]["citation_recall_micro"] == (0 if summary_only else 1)
    assert result["metrics"]["citation_coverage"] == 1
    assert result["metrics"]["unsupported_citation_rate"] == 0
    assert result["metrics"]["retrieval_recall_at_k"] == 1
    assert result["tokens"] == 375 and Decimal(result["cost"]) == Decimal("0.0009")
    assert all(r["model"] == "test-model-version" for r in result["rows"])
    assert result["metrics"]["tool_execution_success"] == 1


def test_observed_gold_rejects_wrong_root_cause_shape(tmp_path):
    path = build_gold(tmp_path / "gold.json")
    cases = json.loads(path.read_text())["cases"]
    preds = {case["id"]: mock_provider(case["input"]) for case in cases}
    preds[cases[0]["id"]]["root_cause"] = ["invalid_fare"]
    r = evaluate(path, preds)
    assert r["metrics"]["schema_valid"] == pytest.approx(2 / 3)
    assert r["metrics"]["root_cause_exact_match"] == pytest.approx(2 / 3)
    assert r["metrics"]["citation_recall_micro"] == pytest.approx(2 / 3)
