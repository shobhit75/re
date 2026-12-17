"""Money helpers. All monetary values are Decimal, never float."""

from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def money(value: Decimal | int | str) -> Decimal:
    if isinstance(value, float):
        raise TypeError("float is not allowed for money; use str or Decimal")
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)
