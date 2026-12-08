"""Late fees. Amounts in cents."""

from datetime import date

from invoicer.dates import days_overdue
from invoicer.errors import InvoiceError
from invoicer.models import Invoice
from invoicer.money import percent_of
from invoicer.totals import outstanding

GRACE_DAYS = 15        # no fee until the invoice is more than this many days past due
PERIOD_DAYS = 30       # each started period after the grace period adds one step
RATE_BP = 150          # 1.5% of the outstanding amount per started period
CAP_BP = 1000          # total fee never exceeds 10% of the outstanding amount


def late_fee(invoice: Invoice, today: date) -> int:
    if invoice.due is None:
        raise InvoiceError("late_fee.no_due_date", invoice.number)
    over = days_overdue(invoice.due, today) - GRACE_DAYS
    if over <= 0:
        return 0
    periods = -(-over // PERIOD_DAYS)   # ceil: a started period counts in full
    return percent_of(outstanding(invoice), min(periods * RATE_BP, CAP_BP))
