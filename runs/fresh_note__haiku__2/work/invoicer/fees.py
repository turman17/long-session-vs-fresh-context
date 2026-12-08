"""Late fees. Returns cents (int).

Policy (from finance):
- No fee until the invoice is more than 15 days past due.
- After that, 1.5% of the outstanding amount for each started 30-day period.
- Never more than 10% of the outstanding amount.
"""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_BP = 150        # 1.5% per period
CAP_BP = 1000        # 10% of outstanding


def late_fee(inv: Invoice, today: date) -> int:
    if inv.due is None:
        raise InvoiceError("late_fee.no_due_date", inv.number)
    days = days_overdue(inv.due, today)
    if days <= GRACE_DAYS:
        return 0
    past_grace = days - GRACE_DAYS
    periods = -(-past_grace // PERIOD_DAYS)  # ceil: a started period counts
    owed = outstanding(inv)
    fee = percent_of(owed, RATE_BP * periods)
    return min(fee, percent_of(owed, CAP_BP))
