import json

import pytest

from lakehouse_lab.dataset import ENTITIES, export, golden, records

pytestmark = pytest.mark.unit


def test_hand_computed_small_oracle():
    assert golden(3, 7) == {"orders": 3, "gross_cents": 402, "paid_cents": 402}
    assert [r["amount_cents"] for r in records("orders", 3, 7)] == [121, 134, 147]


def test_repeatable_export(tmp_path):
    export(tmp_path, 18, 7)
    first = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    export(tmp_path, 18, 7)
    assert first == {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    for name in ENTITIES:
        assert (tmp_path / f"{name}.csv").exists()
        assert json.loads((tmp_path / f"{name}.jsonl").read_text().splitlines()[0])
    assert len(list(records("orders", 18, 7))) == 18
