"""Late fees. Amounts in cents."""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_BP_PER_PERIOD = 150   # 1.5% of the outstanding amount per started period
CAP_BP = 1000              # total fee capped at 10% of the outstanding amount


def late_fee(invoice: Invoice, today: date) -> int:
    """Fee for `invoice` as of `today`, in cents.

    Nothing is charged during the grace period. After it, every started
    30-day period costs 1.5% of the outstanding amount, capped at 10%.
    """
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    late_days = days_overdue(invoice.due, today) - GRACE_DAYS
    if late_days <= 0:
        return 0
    periods = -(-late_days // PERIOD_DAYS)   # ceil
    return percent_of(outstanding(invoice), min(periods * RATE_BP_PER_PERIOD, CAP_BP))
