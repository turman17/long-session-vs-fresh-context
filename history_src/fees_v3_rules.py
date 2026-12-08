"""Late fees, now driven by the rules engine (see invoicer/rules/config.py)."""

from datetime import date

import invoicer.rules.config  # noqa: F401  (registers the rules)
from invoicer.models import Invoice
from invoicer.rules.engine import evaluate


def late_fee(invoice: Invoice, today: date) -> int:
    if invoice.due is None:
        raise ValueError(f"invoice {invoice.number} has no due date")
    return sum(line.amount for line in evaluate(invoice, today) if line.rule == "late_fee")
