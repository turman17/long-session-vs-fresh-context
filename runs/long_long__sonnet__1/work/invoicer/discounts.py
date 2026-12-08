"""Discount codes.

A code is either a percentage (basis points) or a fixed amount (cents).
A discount never takes the subtotal below zero.
"""

from dataclasses import dataclass

from invoicer.errors import InvoiceError
from invoicer.money import percent_of


@dataclass(frozen=True)
class Discount:
    code: str
    basis_points: int = 0    # percentage discount
    fixed: int = 0           # fixed discount in cents
    min_subtotal: int = 0    # cents


CODES = {
    "WELCOME10": Discount("WELCOME10", basis_points=1000),
    "LOYAL5": Discount("LOYAL5", basis_points=500),
    "BIG50": Discount("BIG50", fixed=5000, min_subtotal=50000),
    "EDU20": Discount("EDU20", basis_points=2000),
    "PARTNER15": Discount("PARTNER15", basis_points=1500, min_subtotal=100000),
}


def lookup(code: str) -> Discount:
    try:
        return CODES[code.strip().upper()]
    except KeyError:
        raise InvoiceError("discounts.unknown_code", code) from None


def discount_for(code: str, subtotal: int) -> int:
    d = lookup(code)
    if subtotal < d.min_subtotal:
        return 0
    amount = percent_of(subtotal, d.basis_points) if d.basis_points else d.fixed
    return min(amount, subtotal)
