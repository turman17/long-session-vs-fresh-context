from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)   # make_invoice default; total is 10400 cents


def on(days_late):
    return DUE + timedelta(days=days_late)


@pytest.mark.parametrize("days_late", [-5, 0, 1, 15])
def test_no_fee_within_grace(make_invoice, days_late):
    assert late_fee(make_invoice(), on(days_late)) == 0


@pytest.mark.parametrize("days_late,fee", [
    (16, 156),     # first period started: 1.5% of 10400
    (45, 156),     # last day of first period
    (46, 312),     # second period started: 3%
    (76, 468),     # third: 4.5%
    (196, 1040),   # 7th period: 10.5% -> capped at 10%
    (1000, 1040),  # stays capped
])
def test_fee_per_started_period(make_invoice, days_late, fee):
    assert late_fee(make_invoice(), on(days_late)) == fee


def test_fee_is_on_outstanding_amount(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])   # 6400 left
    assert late_fee(inv, on(16)) == 96             # 1.5% of 6400


def test_no_fee_when_paid_in_full(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, on(100)) == 0


def test_fee_rounds_half_up(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400 - 1010)])   # 1010 left: 15.15 -> 15
    assert late_fee(inv, on(16)) == 15
    inv = make_invoice(payments=[payment(10400 - 1030)])   # 1030 left: 15.45 -> 15
    assert late_fee(inv, on(16)) == 15
    inv = make_invoice(payments=[payment(10400 - 1050)])   # 1050 left: 15.75 -> 16
    assert late_fee(inv, on(16)) == 16


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), on(100))
    assert e.value.code == "late_fee.no_due_date"
