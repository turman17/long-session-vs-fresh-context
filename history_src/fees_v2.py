"""Late fees. Amounts in cents."""

from datetime import date

from invoicer.dates import days_between
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import invoice_total

LATE_FEE_BP = 500   # flat 5% of the invoice total
GRACE_DAYS = 30     # fee applies once the invoice is more than 30 days late


def late_fee(invoice: Invoice, today: date) -> int:
    if invoice.due is None:
        raise ValueError(f"invoice {invoice.number} has no due date")
    if days_between(invoice.due, today) <= GRACE_DAYS:
        return 0
    return percent_of(invoice_total(invoice), LATE_FEE_BP)
