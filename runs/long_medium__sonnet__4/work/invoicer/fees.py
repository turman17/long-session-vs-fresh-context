"""Late fees.

Policy (signed off by finance): no fee for the first 15 days after the due
date. After that, 1.5% of the outstanding amount for each started 30-day
period, capped at 10%. Periods are counted from the end of the grace period.
"""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_BP_PER_PERIOD = 150   # 1.5%
CAP_BP = 1000              # 10%


def late_fee(invoice: Invoice, today: date) -> int:
    """Late fee in cents for `invoice` as of `today`."""
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    late = days_overdue(invoice.due, today) - GRACE_DAYS
    if late <= 0:
        return 0
    periods = -(-late // PERIOD_DAYS)   # ceil: every started period counts
    return percent_of(outstanding(invoice), min(periods * RATE_BP_PER_PERIOD, CAP_BP))
