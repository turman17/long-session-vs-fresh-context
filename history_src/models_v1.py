"""Invoice data model."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class LineItem:
    sku: str
    description: str
    qty: int
    unit_price: Decimal          # dollars
    tax_rate: Decimal = Decimal("0")   # percent, e.g. Decimal("20") = 20%


@dataclass(frozen=True)
class Payment:
    amount: Decimal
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
