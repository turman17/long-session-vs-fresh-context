"""Late fees, per finance's policy. Returns cents (int)."""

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


def late_fee(inv: Invoice, today: date) -> int:
    """Late fee in cents on the outstanding amount.

    Nothing until more than 15 days past due. After that, 1.5% per started
    30-day period beyond the grace period, capped at 10% of outstanding.
    """
    if inv.due is None:
        raise InvoiceError("late_fee.no_due_date", inv.number)
    past_grace = days_overdue(inv.due, today) - GRACE_DAYS
    if past_grace <= 0:
        return 0
    periods = -(-past_grace // PERIOD_DAYS)
    base = outstanding(inv)
    fee = percent_of(base, RATE_BP_PER_PERIOD * periods)
    return min(fee, percent_of(base, CAP_BP))
