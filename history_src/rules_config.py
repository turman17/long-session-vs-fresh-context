"""Fee rules configuration. Finance owns these numbers."""

from invoicer.dates import days_between
from invoicer.money import percent_of
from invoicer.rules.engine import Rule, register
from invoicer.totals import invoice_total

LATE_FEE = {"grace_days": 30, "basis_points": 500}

register(Rule(
    name="late_fee",
    when=lambda ctx: ctx.invoice.due is not None
    and days_between(ctx.invoice.due, ctx.today) > LATE_FEE["grace_days"],
    amount=lambda ctx: percent_of(invoice_total(ctx.invoice), LATE_FEE["basis_points"]),
))
