"""Plain-text rendering of an invoice (used in emails and the CLI)."""

from invoicer.models import Invoice
from invoicer.money import format_cents
from invoicer.totals import amount_paid, discount_total, invoice_total, line_net, outstanding, subtotal, tax_total

WIDTH = 64


def _row(left: str, right: str) -> str:
    gap = WIDTH - len(left) - len(right)
    return left + " " * max(gap, 1) + right


def render_text(inv: Invoice) -> str:
    out = [f"INVOICE {inv.number}".center(WIDTH), "=" * WIDTH]
    out.append(_row(f"Customer: {inv.customer}", f"Issued: {inv.issued.isoformat()}"))
    out.append(_row(f"Region: {inv.region}", f"Due: {inv.due.isoformat() if inv.due else 'on receipt'}"))
    out.append("-" * WIDTH)
    for line in inv.lines:
        desc = line.description if len(line.description) <= 34 else line.description[:31] + "..."
        out.append(_row(f"{line.qty:>3} x {desc}", format_cents(line_net(line))))
    out.append("-" * WIDTH)
    out.append(_row("Subtotal", format_cents(subtotal(inv))))
    if inv.discount_code:
        out.append(_row(f"Discount ({inv.discount_code})", "-" + format_cents(discount_total(inv))))
    out.append(_row("Tax", format_cents(tax_total(inv))))
    out.append(_row("Total", format_cents(invoice_total(inv))))
    if inv.payments:
        out.append(_row("Paid", "-" + format_cents(amount_paid(inv))))
        out.append(_row("Balance due", format_cents(outstanding(inv))))
    if inv.notes:
        out += ["", inv.notes]
    return "\n".join(out) + "\n"
