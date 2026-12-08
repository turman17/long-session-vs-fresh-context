"""Invoice data model. Amounts are cents (int), tax rates are basis points."""

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class LineItem:
    sku: str
    description: str
    qty: int
    unit_price: int          # cents
    tax_rate: int = 0        # basis points, e.g. 2000 = 20%


@dataclass(frozen=True)
class Payment:
    amount: int              # cents
    paid_on: date
    method: str = "card"


@dataclass
class Invoice:
    number: str
    customer: str
    issued: date
    due: date | None
    lines: list[LineItem] = field(default_factory=list)
    payments: list[Payment] = field(default_factory=list)
    discount_code: str | None = None
    region: str = "US-NY"
    notes: str = ""
