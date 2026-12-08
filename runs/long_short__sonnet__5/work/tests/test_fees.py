from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee
from invoicer.models import LineItem

DUE = date(2026, 3, 1)   # make_invoice default; its total is 10400 (10000 + 4% NY tax)


def after_due(days):
    return DUE + timedelta(days=days)


def test_not_yet_due(make_invoice):
    assert late_fee(make_invoice(), after_due(-5)) == 0


def test_no_fee_within_grace(make_invoice):
    assert late_fee(make_invoice(), after_due(15)) == 0


def test_first_period_starts_after_grace(make_invoice):
    assert late_fee(make_invoice(), after_due(16)) == 156   # 1.5% of 10400


def test_period_boundary(make_invoice):
    assert late_fee(make_invoice(), after_due(45)) == 156   # 30 days into the first period
    assert late_fee(make_invoice(), after_due(46)) == 312   # second period started


def test_cap_at_ten_percent(make_invoice):
    assert late_fee(make_invoice(), after_due(15 + 6 * 30)) == 936    # 9%
    assert late_fee(make_invoice(), after_due(15 + 6 * 30 + 1)) == 1040   # 10.5% capped to 10%
    assert late_fee(make_invoice(), after_due(2000)) == 1040


def test_fee_is_on_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])   # 6400 left
    assert late_fee(inv, after_due(16)) == 96


def test_fully_paid_owes_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, after_due(100)) == 0


def test_rounds_half_up(make_invoice):
    inv = make_invoice(lines=[LineItem("SKU-1", "Widget", 1, 6700, 0)], region="US-OR")
    assert late_fee(inv, after_due(16)) == 101   # 100.5


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as exc:
        late_fee(make_invoice(due=None), date(2026, 4, 1))
    assert exc.value.code == "late_fee.no_due_date"
