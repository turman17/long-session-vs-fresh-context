"""Late fees. Amounts are cents (int), rates are basis points.

Policy (finance, signed off):
- 15-day grace period after the due date. No fee while days late <= 15.
- After the grace period, 1.5% of the outstanding amount for each started
  30-day period.
- Capped at 10% of the outstanding amount.
"""

from datetime import date

from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_BP = 150       # 1.5% per started period
CAP_BP = 1000       # 10% of outstanding


def late_fee(inv: Invoice, today: date) -> int:
    """Late fee in cents for `inv` as of `today`. 0 if not past the grace period."""
    if inv.due is None:
        raise InvoiceError("late_fee.no_due_date", inv.number)
    days_late = (today - inv.due).days
    if days_late <= GRACE_DAYS:
        return 0
    periods = (days_late - GRACE_DAYS + PERIOD_DAYS - 1) // PERIOD_DAYS
    base = outstanding(inv)
    return min(percent_of(base, RATE_BP * periods), percent_of(base, CAP_BP))
