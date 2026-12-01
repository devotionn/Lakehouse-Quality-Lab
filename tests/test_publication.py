import pytest
from lakehouse_lab.publication import pinned_table, model_tables

pytestmark = pytest.mark.unit


def test_pinned_manifest_identifiers():
    table = "lab.dwd.orders"
    assert pinned_table({"snapshots": {table: 7}}, table) == table + " VERSION AS OF 7"
    for invalid in (0, -1, True, "7"):
        with pytest.raises(ValueError):
            pinned_table({"snapshots": {table: invalid}}, table)
    with pytest.raises(ValueError):
        pinned_table({"snapshots": {}}, "lab.unknown")
    with pytest.raises(KeyError):
        pinned_table({"snapshots": {}}, table)
    assert table in model_tables(1)
    assert "lab.qa_2_dwd.orders" in model_tables(2)
    assert "lab.ods.orders" in model_tables(2)
