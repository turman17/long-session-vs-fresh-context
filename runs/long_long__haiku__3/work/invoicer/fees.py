"""Late fees: 15-day grace after the due date, then 1.5% per started 30-day period, capped at 10%.

The fee is based on the outstanding amount (total minus payments), not the total.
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
CAP_BP = 1000    # 10% of outstanding


def late_fee(invoice: Invoice, today: date) -> int:
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    days_past_grace = days_overdue(invoice.due, today) - GRACE_DAYS
    if days_past_grace <= 0:
        return 0
    periods = -(-days_past_grace // PERIOD_DAYS)  # ceiling division: a started period counts
    return percent_of(outstanding(invoice), min(periods * RATE_BP, CAP_BP))
