"""Late fees (finance policy, final version)."""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_BP = 150      # 1.5% per started period
CAP_BP = 1000      # never more than 10% of the outstanding amount


def late_fee(invoice: Invoice, today: date) -> int:
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    owed = outstanding(invoice)
    late = days_overdue(invoice.due, today) - GRACE_DAYS
    if owed <= 0 or late <= 0:
        return 0
    periods = -(-late // PERIOD_DAYS)
    return min(percent_of(owed, RATE_BP * periods), percent_of(owed, CAP_BP))
