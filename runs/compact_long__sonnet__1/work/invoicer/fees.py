"""Late fees. Amounts are cents (int), rates are basis points."""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_PER_PERIOD_BP = 150     # 1.5%
CAP_BP = 1000                # 10%


def late_fee(invoice: Invoice, today: date) -> int:
    """Late fee in cents on the outstanding amount.

    No fee through the 15-day grace period after the due date. After that,
    1.5% per started 30-day period, capped at 10%.
    """
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    past_grace = days_overdue(invoice.due, today) - GRACE_DAYS
    if past_grace <= 0:
        return 0
    periods = -(-past_grace // PERIOD_DAYS)  # ceil
    rate = min(periods * RATE_PER_PERIOD_BP, CAP_BP)
    return percent_of(outstanding(invoice), rate)
