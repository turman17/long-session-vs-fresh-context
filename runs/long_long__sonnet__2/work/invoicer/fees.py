"""Late fees. Amounts in cents.

Policy: 15 days of grace after the due date, then 1.5% of the outstanding
amount for each started 30-day period after the grace, capped at 10%.
"""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15
PERIOD_DAYS = 30
RATE_BP = 150       # per started period
CAP_BP = 1000


def late_fee(invoice: Invoice, today: date) -> int:
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    overdue = days_overdue(invoice.due, today) - GRACE_DAYS
    if overdue <= 0:
        return 0
    periods = -(-overdue // PERIOD_DAYS)   # ceil
    return percent_of(outstanding(invoice), min(periods * RATE_BP, CAP_BP))
