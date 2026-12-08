"""Invoice totals (Decimal dollars)."""

from decimal import Decimal

from invoicer.discounts import discount_for
from invoicer.models import Invoice, LineItem
from invoicer.money import ZERO, percent, quantize
from invoicer.tax import effective_rate, is_exempt


def line_net(line: LineItem) -> Decimal:
    return quantize(line.unit_price * line.qty)


def subtotal(inv: Invoice) -> Decimal:
    return sum((line_net(line) for line in inv.lines), ZERO)


def discount_total(inv: Invoice) -> Decimal:
    if not inv.discount_code:
        return ZERO
    return discount_for(inv.discount_code, subtotal(inv))


def tax_total(inv: Invoice) -> Decimal:
    sub = subtotal(inv)
    if sub == 0:
        return ZERO
    disc = discount_total(inv)
    tax = ZERO
    for line in inv.lines:
        if is_exempt(line.sku):
            continue
        net = line_net(line)
        share = net - quantize(disc * net / sub)
        tax += percent(share, effective_rate(inv.region, line.tax_rate))
    return tax


def get_total(inv: Invoice) -> Decimal:
    """Subtotal - discount + tax."""
    return subtotal(inv) - discount_total(inv) + tax_total(inv)


def amount_paid(inv: Invoice) -> Decimal:
    return sum((p.amount for p in inv.payments), ZERO)
