"""Late fees. Returns cents (int)."""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_BP = 150       # 1.5% per started period
CAP_BP = 1000       # 10% of the outstanding amount


def late_fee(inv: Invoice, today: date) -> int:
    """Late fee in cents: 1.5% of outstanding per started 30-day period after a
    15-day grace period, capped at 10% of outstanding."""
    if inv.due is None:
        raise InvoiceError("late_fee.no_due_date", inv.number)
    past_grace = days_overdue(inv.due, today) - GRACE_DAYS
    if past_grace <= 0:
        return 0
    periods = -(-past_grace // PERIOD_DAYS)
    return percent_of(outstanding(inv), min(periods * RATE_BP, CAP_BP))
