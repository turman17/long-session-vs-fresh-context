"""Late fees. Policy (finance): 15 days grace, then 1.5% of the outstanding
amount per started 30-day period, capped at 10%."""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
PERIOD_BP = 150
CAP_BP = 1000


def late_fee(invoice: Invoice, today: date) -> int:
    """Late fee in cents as of `today`. 0 while within grace."""
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    past_grace = days_overdue(invoice.due, today) - GRACE_DAYS
    if past_grace <= 0:
        return 0
    periods = -(-past_grace // PERIOD_DAYS)
    bp = min(PERIOD_BP * periods, CAP_BP)
    return percent_of(outstanding(invoice), bp)
