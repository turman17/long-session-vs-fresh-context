"""Late fees.

Policy (signed off by finance):
- 15-day grace period after the due date. Nothing is charged on or before day 15.
- After grace, 1.5% of the outstanding amount for each started 30-day period.
  Periods are counted from the end of the grace period.
- Total late fee is capped at 10% of the outstanding amount.
"""

from datetime import date

from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_BP = 150       # 1.5% per started period
CAP_BP = 1000      # 10% of outstanding


def late_fee(invoice: Invoice, today: date) -> int:
    """Late fee in cents for `invoice` as of `today`. 0 if not yet chargeable."""
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    days_late = (today - invoice.due).days
    chargeable = days_late - GRACE_DAYS
    if chargeable <= 0:
        return 0
    periods = -(-chargeable // PERIOD_DAYS)  # started periods, rounded up
    base = outstanding(invoice)
    fee = percent_of(base, RATE_BP * periods)
    return min(fee, percent_of(base, CAP_BP))
