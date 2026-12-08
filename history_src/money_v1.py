"""Money helpers.

Amounts are Decimal dollars, always quantized to whole cents.
Rounding is banker's rounding (ROUND_HALF_EVEN) everywhere, so that
long columns of amounts don't drift upwards.
"""

from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def to_money(text: str) -> Decimal:
    """Parse "12.50" / "-3" / "1,200.00" into a Decimal amount."""
    s = text.strip().replace(",", "")
    try:
        amount = Decimal(s)
    except InvalidOperation:
        raise ValueError(f"bad amount: {text!r}") from None
    if amount.as_tuple().exponent < -2:
        raise ValueError(f"bad amount: {text!r}")
    return quantize(amount)


def quantize(amount: Decimal) -> Decimal:
    return amount.quantize(CENT, rounding=ROUND_HALF_EVEN)


def format_money(amount: Decimal, symbol: str = "$") -> str:
    sign = "-" if amount < 0 else ""
    return f"{sign}{symbol}{abs(amount):,.2f}"


def percent(amount: Decimal, pct: Decimal) -> Decimal:
    """pct percent of amount, e.g. percent(Decimal("200"), Decimal("5")) == Decimal("10.00")."""
    return quantize(amount * pct / Decimal(100))
