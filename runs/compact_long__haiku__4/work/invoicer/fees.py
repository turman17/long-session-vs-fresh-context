"""Late fees.

Policy (finance, signed off):
- 15-day grace period after the due date. No fee while days overdue <= 15.
- After grace, 1.5% of the outstanding amount for each started 30-day period,
  counted from the end of the grace period.
- Total late fee is capped at 10% of the outstanding amount.
"""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_PER_PERIOD = 150    # basis points, 1.5%
CAP = 1000               # basis points, 10%


def late_fee(invoice: Invoice, today: date) -> int:
    """Late fee in cents owed on `invoice` as of `today`. Raises if there is no due date."""
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    past_grace = days_overdue(invoice.due, today) - GRACE_DAYS
    if past_grace <= 0:
        return 0
    periods = -(-past_grace // PERIOD_DAYS)    # ceil division: started periods
    rate = min(periods * RATE_PER_PERIOD, CAP)
    return percent_of(outstanding(invoice), rate)
