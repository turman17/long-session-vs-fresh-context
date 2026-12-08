from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)   # default invoice: total 10400 (2 x 5000 + 4% NY tax)


def after(days):
    return DUE + timedelta(days=days)


def test_not_yet_due(make_invoice):
    assert late_fee(make_invoice(), after(-5)) == 0


def test_within_grace(make_invoice):
    assert late_fee(make_invoice(), after(15)) == 0


def test_first_period_starts_after_grace(make_invoice):
    assert late_fee(make_invoice(), after(16)) == 156   # 1.5% of 10400


def test_period_boundaries(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, after(45)) == 156    # 30 days into the first period
    assert late_fee(inv, after(46)) == 312    # second period started
    assert late_fee(inv, after(76)) == 468    # third period started


def test_cap_at_ten_percent(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, after(15 + 6 * 30)) == 936     # 6 periods = 9%
    assert late_fee(inv, after(15 + 6 * 30 + 1)) == 1040  # 7 periods would be 10.5%
    assert late_fee(inv, after(2000)) == 1040


def test_based_on_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(5400)])   # 5000 left
    assert late_fee(inv, after(16)) == 75


def test_fully_paid_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, after(100)) == 0


def test_rounds_half_up(make_invoice):
    # 1.5% of 10100 = 151.5 -> 152 (outstanding 10100: 2 x 5000 + 100 untaxed)
    from invoicer.models import LineItem
    inv = make_invoice(lines=[LineItem("EDU-1", "Exempt", 1, 10100, 0)])
    assert late_fee(inv, after(16)) == 152


def test_no_due_date_raises(make_invoice):
    with pytest.raises(InvoiceError) as exc:
        late_fee(make_invoice(due=None), after(100))
    assert exc.value.code == "late_fee.no_due_date"
