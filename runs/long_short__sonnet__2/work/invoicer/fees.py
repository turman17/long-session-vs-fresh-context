"""Late fees. Amounts in cents."""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15        # no fee until more than 15 days past due
PERIOD_DAYS = 30       # a "month" is a started 30-day period after the grace
RATE_BP_PER_PERIOD = 150   # 1.5% of the outstanding amount per period
CAP_BP = 1000          # total fee is capped at 10% of the outstanding amount


def late_fee(invoice: Invoice, today: date) -> int:
    """1.5% of the outstanding amount per started 30-day period past the
    15-day grace, capped at 10%."""
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    late_days = days_overdue(invoice.due, today) - GRACE_DAYS
    if late_days <= 0:
        return 0
    periods = -(-late_days // PERIOD_DAYS)   # ceil
    rate_bp = min(periods * RATE_BP_PER_PERIOD, CAP_BP)
    return percent_of(outstanding(invoice), rate_bp)
