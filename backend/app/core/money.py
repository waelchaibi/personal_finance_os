from decimal import Decimal

TWOPLACES = Decimal("0.01")


def as_money(value: Decimal | str | int) -> Decimal:
    """Parse a money value as Decimal quantized to two places. Never uses float."""
    if isinstance(value, float):
        raise TypeError("money values must not use float")
    quantized = Decimal(value).quantize(TWOPLACES)
    return quantized


def money_to_string(value: Decimal) -> str:
    return format(as_money(value), "f")
