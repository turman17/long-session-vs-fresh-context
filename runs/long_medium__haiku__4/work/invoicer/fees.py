"""Late fees, per finance policy. Amounts in cents.

- No fee for the first 15 days after the due date.
- After that, 1.5% of the outstanding amount for each started 30-day period.
- Total late fees are capped at 10% of the outstanding amount.
"""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_BP = 150   # 1.5% per started period
CAP_BP = 1000   # 10% of outstanding, all periods together


def late_fee(invoice: Invoice, today: date) -> int:
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    days_late = days_overdue(invoice.due, today)
    if days_late <= GRACE_DAYS:
        return 0
    # ceiling division: any started period counts as a full period
    periods = -(-(days_late - GRACE_DAYS) // PERIOD_DAYS)
    return percent_of(outstanding(invoice), min(periods * RATE_BP, CAP_BP))
