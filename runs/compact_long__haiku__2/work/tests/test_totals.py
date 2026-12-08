from invoicer.models import LineItem
from invoicer.totals import amount_paid, invoice_total, outstanding, subtotal, tax_total


def test_subtotal_and_tax(make_invoice):
    inv = make_invoice()  # 2 x $50.00 in US-NY (4%)
    assert subtotal(inv) == 10000
    assert tax_total(inv) == 400
    assert invoice_total(inv) == 10400


def test_line_rate_wins(make_invoice):
    inv = make_invoice(lines=[LineItem("SKU-1", "Widget", 1, 10000, 2000)])
    assert tax_total(inv) == 2000


def test_exempt_sku(make_invoice):
    inv = make_invoice(lines=[LineItem("EDU-7", "Course", 1, 10000, 0)])
    assert tax_total(inv) == 0


def test_discount_before_tax(make_invoice):
    inv = make_invoice(discount_code="WELCOME10")
    assert invoice_total(inv) == 10000 - 1000 + 360


def test_outstanding(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])
    assert amount_paid(inv) == 4000
    assert outstanding(inv) == 6400
    inv.payments.append(payment(9999))
    assert outstanding(inv) == 0
