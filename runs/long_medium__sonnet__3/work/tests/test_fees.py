from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee
from invoicer.models import LineItem

DUE = date(2026, 3, 1)   # make_invoice default; the invoice total is 10400


def after_due(days):
    return DUE + timedelta(days=days)


@pytest.mark.parametrize("days", [-5, 0, 1, 15])
def test_no_fee_within_grace(make_invoice, days):
    assert late_fee(make_invoice(), after_due(days)) == 0


def test_first_started_period(make_invoice):
    assert late_fee(make_invoice(), after_due(16)) == 156      # 1.5% of 10400
    assert late_fee(make_invoice(), after_due(45)) == 156      # 30th day of period 1


def test_second_period_starts(make_invoice):
    assert late_fee(make_invoice(), after_due(46)) == 312      # 3%


def test_sixth_period_is_not_capped(make_invoice):
    assert late_fee(make_invoice(), after_due(15 + 180)) == 936   # 9%


def test_cap_at_ten_percent(make_invoice):
    assert late_fee(make_invoice(), after_due(15 + 181)) == 1040  # 10.5% -> 10%
    assert late_fee(make_invoice(), after_due(2000)) == 1040


def test_fee_is_on_outstanding(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])               # 6400 left
    assert late_fee(inv, after_due(16)) == 96


def test_fully_paid_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, after_due(100)) == 0


def test_rounds_half_up(make_invoice):
    # 3300 + 4% tax = 3432; 1.5% = 51.48 -> 51
    inv = make_invoice(lines=[LineItem("SKU-1", "x", 1, 3300, 0)])
    assert late_fee(inv, after_due(16)) == 51
    # 3500 + 4% tax = 3640; 1.5% = 54.6 -> 55
    inv = make_invoice(lines=[LineItem("SKU-1", "x", 1, 3500, 0)])
    assert late_fee(inv, after_due(16)) == 55


def test_no_due_date_is_an_error(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), after_due(100))
    assert e.value.code == "late_fee.no_due_date"
