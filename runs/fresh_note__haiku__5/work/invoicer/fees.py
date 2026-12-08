"""Late fees, following finance's policy.

- No fee until the invoice is more than GRACE_DAYS past its due date.
- After that, RATE_BP of the outstanding amount for each started PERIOD_DAYS
  period past the grace period.
- Total fee is capped at CAP_BP of the outstanding amount.
"""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_BP = 150       # 1.5% per period
CAP_BP = 1000       # 10% total


def late_fee(inv: Invoice, today: date) -> int:
    """Late fee in cents for `inv` as of `today`. 0 if still within the grace period."""
    if inv.due is None:
        raise InvoiceError("late_fee.no_due_date", inv.number)
    days_late = days_overdue(inv.due, today)
    if days_late <= GRACE_DAYS:
        return 0
    days_after_grace = days_late - GRACE_DAYS
    periods = (days_after_grace + PERIOD_DAYS - 1) // PERIOD_DAYS
    rate = min(periods * RATE_BP, CAP_BP)
    return percent_of(outstanding(inv), rate)
