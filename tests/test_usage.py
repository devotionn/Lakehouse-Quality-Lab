from decimal import Decimal
import pytest
from lakehouse_lab.usage import Usage, estimate

pytestmark = pytest.mark.unit


def test_usage_rates_and_unknown_values():
    partial = estimate(Usage("tenant", "run", Decimal("2")), Decimal("0.01"), Decimal("0.10"))
    assert partial["experimental"] and partial["hypothetical_compute_cost"] == "0.02"
    assert partial["total_cost"] is None
    measured = estimate(
        Usage("tenant", "run", Decimal("2"), 2**30), Decimal("0.01"), Decimal("0.10")
    )
    assert Decimal(measured["total_cost"]) == Decimal("0.12")
    with pytest.raises(ValueError):
        estimate(Usage("tenant", "run", Decimal("-1")), Decimal("1"), Decimal("1"))
