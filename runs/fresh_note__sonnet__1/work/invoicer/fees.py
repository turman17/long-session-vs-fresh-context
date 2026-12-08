"""Late fees. Returns cents (int)."""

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

    Nothing until more than 15 days past due. Then 1.5% for each started
    30-day period after the grace period, capped at 10%.
    """
    if inv.due is None:
        raise InvoiceError("late_fee.no_due_date", inv.number)
    late_days = days_overdue(inv.due, today) - GRACE_DAYS
    if late_days <= 0:
        return 0
    periods = -(-late_days // PERIOD_DAYS)
    rate = min(periods * RATE_BP_PER_PERIOD, CAP_BP)
    return percent_of(outstanding(inv), rate)
