"""Invoice totals. Everything here returns cents (int)."""

from invoicer.discounts import discount_for
from invoicer.models import Invoice, LineItem
from invoicer.money import percent_of
from invoicer.tax import effective_rate, is_exempt


def line_net(line: LineItem) -> int:
    return line.qty * line.unit_price


def subtotal(inv: Invoice) -> int:
    return sum(line_net(line) for line in inv.lines)


def discount_total(inv: Invoice) -> int:
    if not inv.discount_code:
        return 0
    return discount_for(inv.discount_code, subtotal(inv))


def tax_total(inv: Invoice) -> int:
    """Tax per line, after the discount is spread over lines by their share of the subtotal."""
    sub = subtotal(inv)
    if sub == 0:
        return 0
    disc = discount_total(inv)
    tax = 0
    for line in inv.lines:
        if is_exempt(line.sku):
            continue
        net = line_net(line)
        share = net - (disc * net) // sub
        tax += percent_of(share, effective_rate(inv.region, line.tax_rate))
    return tax


def invoice_total(inv: Invoice) -> int:
    """Subtotal - discount + tax, in cents."""
    return subtotal(inv) - discount_total(inv) + tax_total(inv)


def amount_paid(inv: Invoice) -> int:
    return sum(p.amount for p in inv.payments)


def outstanding(inv: Invoice) -> int:
    """What the customer still owes, in cents. Never negative."""
    return max(invoice_total(inv) - amount_paid(inv), 0)
