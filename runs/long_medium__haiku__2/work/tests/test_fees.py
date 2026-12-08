from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee
from invoicer.models import LineItem

DUE = date(2026, 3, 1)


def days_after_due(n):
    return DUE + timedelta(days=n)


def test_no_fee_within_grace(make_invoice):
    assert late_fee(make_invoice(due=DUE), days_after_due(15)) == 0


def test_first_started_period(make_invoice):
    # 10400 * 1.5% = 156
    assert late_fee(make_invoice(due=DUE), days_after_due(16)) == 156
    assert late_fee(make_invoice(due=DUE), days_after_due(45)) == 156


def test_next_started_period(make_invoice):
    assert late_fee(make_invoice(due=DUE), days_after_due(46)) == 312


def test_cap_at_ten_percent(make_invoice):
    inv = make_invoice(due=DUE)  # total 10400, cap 1040
    assert late_fee(inv, days_after_due(195)) == 936    # 6 periods = 9%
    assert late_fee(inv, days_after_due(225)) == 1040   # 7 periods = 10.5%, capped
    assert late_fee(inv, days_after_due(900)) == 1040


def test_fee_uses_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(due=DUE, payments=[payment(4000)])  # outstanding 6400
    assert late_fee(inv, days_after_due(16)) == 96


def test_half_cent_rounds_up(make_invoice):
    # 100 cents * 1.5% = 1.5 cents -> 2 (half up)
    inv = make_invoice(due=DUE, lines=[LineItem("EDU-1", "Seat", 1, 100, 0)])
    assert late_fee(inv, days_after_due(16)) == 2


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), days_after_due(60))
    assert e.value.code == "late_fee.no_due_date"
