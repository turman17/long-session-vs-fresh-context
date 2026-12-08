"""Late fees, per finance's policy.

No fee until the invoice is more than 15 days past due. After the grace
period, 1.5% of the outstanding amount is charged for each started 30-day
period, capped at 10% of the outstanding amount.
"""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
PERIOD_RATE = 150        # basis points per started period (1.5%)
CAP_RATE = 1000          # basis points of outstanding (10%)


def late_fee(invoice: Invoice, today: date) -> int:
    """Late fee in cents as of `today`. 0 during the grace period."""
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    days_past_grace = days_overdue(invoice.due, today) - GRACE_DAYS
    if days_past_grace <= 0:
        return 0
    periods = (days_past_grace + PERIOD_DAYS - 1) // PERIOD_DAYS
    balance = outstanding(invoice)
    fee = percent_of(balance, PERIOD_RATE * periods)
    return min(fee, percent_of(balance, CAP_RATE))
