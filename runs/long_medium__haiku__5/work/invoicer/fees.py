"""Late fees.

No fee within GRACE_DAYS of the due date. After that, RATE_BP is charged per
started PERIOD_DAYS period on the outstanding amount, capped at CAP_BP of the
outstanding amount. Amounts are cents.
"""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_BP = 150    # 1.5% per started period
CAP_BP = 1000    # never more than 10% of the outstanding amount


def late_fee(invoice: Invoice, today: date) -> int:
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    days_past_grace = days_overdue(invoice.due, today) - GRACE_DAYS
    if days_past_grace <= 0:
        return 0
    periods = (days_past_grace + PERIOD_DAYS - 1) // PERIOD_DAYS   # ceiling division
    rate = min(periods * RATE_BP, CAP_BP)
    return percent_of(outstanding(invoice), rate)
