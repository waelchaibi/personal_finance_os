from decimal import Decimal

from app.core.money import as_money
from app.services.analytics.service import _average, _percent


def test_percent_and_average_use_decimal() -> None:
    assert _percent(Decimal("42.50"), Decimal("822.50")) == Decimal("5.17")
    assert _percent(Decimal("10.00"), Decimal("0.00")) is None
    assert _average(as_money("822.50"), 1) == Decimal("822.50")
    try:
        as_money(1.23)  # type: ignore[arg-type]
    except TypeError:
        return
    raise AssertionError("float money must be rejected")
