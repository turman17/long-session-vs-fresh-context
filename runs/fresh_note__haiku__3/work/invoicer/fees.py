"""Late fees, per finance's policy.

No fee until the invoice is more than GRACE_DAYS past its due date. After that,
RATE_BP of the outstanding amount is charged for each started PERIOD_DAYS block,
never more than CAP_BP of the outstanding amount. Returns cents (int).
"""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_BP = 150      # 1.5% per period
CAP_BP = 1000      # 10% of outstanding


def late_fee(inv: Invoice, today: date) -> int:
    if inv.due is None:
        raise InvoiceError("late_fee.no_due_date", inv.number)
    days = days_overdue(inv.due, today)
    if days <= GRACE_DAYS:
        return 0
    periods = -(-(days - GRACE_DAYS) // PERIOD_DAYS)  # ceil division
    rate = min(periods * RATE_BP, CAP_BP)
    return percent_of(outstanding(inv), rate)
