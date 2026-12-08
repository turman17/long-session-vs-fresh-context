"""Late fees."""

from datetime import date
from decimal import Decimal

from invoicer.dates import days_between
from invoicer.models import Invoice
from invoicer.money import ZERO, percent
from invoicer.totals import get_total

LATE_FEE_PCT = Decimal("5")   # flat 5% of the invoice total
GRACE_DAYS = 30               # fee applies once the invoice is more than 30 days late


def late_fee(invoice: Invoice, today: date) -> Decimal:
    if invoice.due is None:
        raise ValueError(f"invoice {invoice.number} has no due date")
    if days_between(invoice.due, today) <= GRACE_DAYS:
        return ZERO
    return percent(get_total(invoice), LATE_FEE_PCT)
