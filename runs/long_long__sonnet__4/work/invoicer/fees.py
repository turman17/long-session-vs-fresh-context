"""Late fees.

Policy (signed off by finance): no fee for 15 days after the due date. After
that, 1.5% of the outstanding amount for each started 30-day period, capped
at 10%. Periods are counted from the end of the grace period.
"""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_BP_PER_PERIOD = 150    # 1.5%
CAP_BP = 1000               # 10%


def late_fee(invoice: Invoice, today: date) -> int:
    """Late fee in cents on what is still outstanding as of `today`."""
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    late_days = days_overdue(invoice.due, today) - GRACE_DAYS
    if late_days <= 0:
        return 0
    periods = -(-late_days // PERIOD_DAYS)    # ceil
    return percent_of(outstanding(invoice), min(periods * RATE_BP_PER_PERIOD, CAP_BP))
