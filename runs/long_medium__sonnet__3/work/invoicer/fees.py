"""Late fees. Amounts in cents."""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15        # no fee until this many days after the due date
PERIOD_DAYS = 30       # a "month" is a started 30-day period
RATE_BP = 150          # 1.5% of the outstanding amount per started period
CAP_BP = 1000          # total fee never exceeds 10% of the outstanding amount


def late_fee(invoice: Invoice, today: date) -> int:
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    days_over = days_overdue(invoice.due, today) - GRACE_DAYS
    if days_over <= 0:
        return 0
    periods = -(-days_over // PERIOD_DAYS)   # ceil
    return percent_of(outstanding(invoice), min(periods * RATE_BP, CAP_BP))
