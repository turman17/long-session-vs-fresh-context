"""Late fees. Amounts in cents.

Policy (signed off by finance): no fee during a 15-day grace period after the
due date. After that, 1.5% of the outstanding amount for each started 30-day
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
PERIOD_BP = 150     # 1.5% per started period
CAP_BP = 1000       # 10% of the outstanding amount


def late_fee(invoice: Invoice, today: date) -> int:
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    days_after_grace = days_overdue(invoice.due, today) - GRACE_DAYS
    if days_after_grace <= 0:
        return 0
    periods = -(-days_after_grace // PERIOD_DAYS)   # ceil: every started period counts
    return percent_of(outstanding(invoice), min(periods * PERIOD_BP, CAP_BP))
