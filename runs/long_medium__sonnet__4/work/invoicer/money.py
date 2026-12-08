"""Money helpers.

All amounts are integers in cents. Never use float or Decimal for amounts.
Percentages are given in basis points (1% = 100 bp).
"""

from invoicer.errors import InvoiceError


def to_cents(text: str) -> int:
    """Parse "12.50" / "-3" / "1,200.00" into cents."""
    s = text.strip().replace(",", "")
    if not s:
        raise InvoiceError("money.bad_amount", repr(text))
    neg = s.startswith("-")
    if neg:
        s = s[1:]
    whole, _, frac = s.partition(".")
    if not whole.isdigit() or (frac and not frac.isdigit()) or len(frac) > 2:
        raise InvoiceError("money.bad_amount", repr(text))
    cents = int(whole) * 100 + int(frac.ljust(2, "0") or 0)
    return -cents if neg else cents


def format_cents(cents: int, symbol: str = "$") -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{symbol}{cents // 100:,}.{cents % 100:02d}"


def percent_of(cents: int, basis_points: int) -> int:
    """cents * basis_points / 10000, rounded half up (away from zero) to a whole cent."""
    num = abs(cents) * basis_points
    q, r = divmod(num, 10_000)
    if r * 2 >= 10_000:
        q += 1
    return -q if cents < 0 else q


def split_evenly(cents: int, parts: int) -> list[int]:
    """Split an amount into `parts` amounts that differ by at most one cent."""
    if parts <= 0:
        raise InvoiceError("money.bad_split", str(parts))
    base, extra = divmod(cents, parts)
    return [base + 1 if i < extra else base for i in range(parts)]
