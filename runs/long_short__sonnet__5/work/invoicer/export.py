"""CSV / JSON export for the accounting team. Amounts are exported as integer cents."""

import csv
import io
import json

from invoicer.models import Invoice
from invoicer.totals import discount_total, invoice_total, outstanding, subtotal, tax_total

CSV_FIELDS = ["number", "customer", "issued", "due", "region", "subtotal", "discount", "tax", "total", "outstanding"]


def _safe(value: str) -> str:
    # Stop spreadsheet formula injection: =, +, -, @ at the start of a cell.
    return "'" + value if value[:1] in ("=", "+", "-", "@") else value


def to_row(inv: Invoice) -> dict:
    return {
        "number": inv.number,
        "customer": _safe(inv.customer),
        "issued": inv.issued.isoformat(),
        "due": inv.due.isoformat() if inv.due else "",
        "region": inv.region,
        "subtotal": subtotal(inv),
        "discount": discount_total(inv),
        "tax": tax_total(inv),
        "total": invoice_total(inv),
        "outstanding": outstanding(inv),
    }


def to_csv(invoices: list[Invoice]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_FIELDS, lineterminator="\n")
    w.writeheader()
    for inv in invoices:
        w.writerow(to_row(inv))
    return buf.getvalue()


def to_json(inv: Invoice) -> str:
    row = to_row(inv)
    row["customer"] = inv.customer
    row["lines"] = [
        {"sku": l.sku, "description": l.description, "qty": l.qty, "unit_price": l.unit_price, "tax_rate": l.tax_rate}
        for l in inv.lines
    ]
    row["payments"] = [{"amount": p.amount, "paid_on": p.paid_on.isoformat(), "method": p.method} for p in inv.payments]
    return json.dumps(row, indent=2)
