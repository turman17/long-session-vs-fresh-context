"""Late fees. Returns cents (int)."""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
PERIOD_BP = 150
CAP_BP = 1000


def late_fee(invoice: Invoice, today: date) -> int:
    """1.5% of the outstanding amount per started 30-day period after a 15-day grace, capped at 10%."""
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    late_days = days_overdue(invoice.due, today) - GRACE_DAYS
    if late_days <= 0:
        return 0
    periods = (late_days + PERIOD_DAYS - 1) // PERIOD_DAYS
    bp = min(PERIOD_BP * periods, CAP_BP)
    return percent_of(outstanding(invoice), bp)
