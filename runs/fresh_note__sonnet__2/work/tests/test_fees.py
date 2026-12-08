from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), DUE)
    assert e.value.code == "late_fee.no_due_date"


@pytest.mark.parametrize("days", [-5, 0, 15])
def test_no_fee_within_grace(make_invoice, days):
    assert late_fee(make_invoice(), DUE + timedelta(days=days)) == 0


@pytest.mark.parametrize("days,fee", [
    (16, 156),    # 1 period: 1.5% of 10400
    (45, 156),    # last day of period 1
    (46, 312),    # 2 periods
    (76, 468),
    (106, 624),
    (136, 780),
    (166, 936),
    (196, 1040),  # 7 periods = 10.5% -> capped at 10%
    (1000, 1040),
])
def test_fee_periods_and_cap(make_invoice, days, fee):
    assert late_fee(make_invoice(), DUE + timedelta(days=days)) == fee


def test_fee_on_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])  # outstanding 6400
    assert late_fee(inv, DUE + timedelta(days=16)) == 96


def test_fully_paid(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, DUE + timedelta(days=100)) == 0


def test_rounds_half_up(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400 - 1033)])  # outstanding 1033 -> 15.495
    assert late_fee(inv, DUE + timedelta(days=16)) == 15
    inv = make_invoice(payments=[payment(10400 - 1034)])  # 15.51
    assert late_fee(inv, DUE + timedelta(days=16)) == 16
