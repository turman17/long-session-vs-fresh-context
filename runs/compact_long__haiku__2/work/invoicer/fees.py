"""Late fees: 15-day grace, then 1.5% of outstanding per started 30-day period, capped at 10%."""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_BP = 150            # 1.5% per started period, basis points
CAP_BP = 1000            # 10% of outstanding, basis points


def late_fee(invoice: Invoice, today: date) -> int:
    """Late fee in cents as of `today`. 0 while within grace or nothing is outstanding."""
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    late_days = days_overdue(invoice.due, today) - GRACE_DAYS
    if late_days <= 0:
        return 0
    balance = outstanding(invoice)
    if balance == 0:
        return 0
    periods = -(-late_days // PERIOD_DAYS)  # ceiling: a started period counts in full
    return min(percent_of(balance, RATE_BP * periods), percent_of(balance, CAP_BP))
