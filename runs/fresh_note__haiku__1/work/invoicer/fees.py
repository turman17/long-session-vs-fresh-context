"""Late fees, following finance's policy.

No fee until the invoice is more than 15 days past its due date. After that,
1.5% of the outstanding amount for each started 30-day period past the grace
period, never more than 10% of the outstanding amount.
"""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
PER_PERIOD_BP = 150      # 1.5% per started period, in basis points
CAP_BP = 1000            # 10% of outstanding, in basis points


def late_fee(invoice: Invoice, today: date) -> int:
    """Late fee in cents for `invoice` as of `today`. 0 if still within grace."""
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    days = days_overdue(invoice.due, today)
    if days <= GRACE_DAYS:
        return 0
    past_grace = days - GRACE_DAYS
    periods = (past_grace + PERIOD_DAYS - 1) // PERIOD_DAYS  # started periods
    balance = outstanding(invoice)
    fee = percent_of(balance, PER_PERIOD_BP * periods)
    return min(fee, percent_of(balance, CAP_BP))
