"""Late fees.

Policy (signed off by finance): 15 days of grace after the due date, then
1.5% of the outstanding amount for each started 30-day period, capped at
10% of the outstanding amount.
"""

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


def late_fee(invoice: Invoice, today: date) -> int:
    """Late fee in cents as of `today`."""
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    past_grace = days_overdue(invoice.due, today) - GRACE_DAYS
    if past_grace <= 0:
        return 0
    periods = -(-past_grace // PERIOD_DAYS)   # started periods, ceiling division
    return percent_of(outstanding(invoice), min(periods * RATE_BP_PER_PERIOD, CAP_BP))
