"""Late fees.

15-day grace after the due date, then 1.5% of the outstanding amount for
each started 30-day period, capped at 10% of the outstanding amount.
"""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_PER_PERIOD_BP = 150   # 1.5% per started period
CAP_BP = 1000              # 10% maximum


def late_fee(invoice: Invoice, today: date) -> int:
    """Late fee in cents on the amount still outstanding as of `today`."""
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    late = days_overdue(invoice.due, today) - GRACE_DAYS
    if late <= 0:
        return 0
    periods = -(-late // PERIOD_DAYS)   # started periods, rounded up
    rate = min(periods * RATE_PER_PERIOD_BP, CAP_BP)
    return percent_of(outstanding(invoice), rate)
