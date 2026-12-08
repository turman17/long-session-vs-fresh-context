from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)   # make_invoice default; total is 10400 cents


def on_day(n):
    return DUE + timedelta(days=n)


@pytest.mark.parametrize("days", [-10, 0, 1, 15])
def test_no_fee_until_grace_is_over(make_invoice, days):
    assert late_fee(make_invoice(), on_day(days)) == 0


@pytest.mark.parametrize("days,fee", [
    (16, 156),    # period 1: 1.5% of 10400
    (45, 156),    # last day of period 1
    (46, 312),    # period 2: 3%
    (135, 624),   # period 4: 6%
    (195, 936),   # period 6: 9%
])
def test_started_periods(make_invoice, days, fee):
    assert late_fee(make_invoice(), on_day(days)) == fee


def test_capped_at_ten_percent(make_invoice):
    # period 7 would be 10.5%; the cap holds it at 10% of 10400
    assert late_fee(make_invoice(), on_day(196)) == 1040
    assert late_fee(make_invoice(), on_day(3000)) == 1040


def test_fee_is_on_outstanding_amount(make_invoice, payment):
    inv = make_invoice(payments=[payment(5400)])   # 5000 left
    assert late_fee(inv, on_day(16)) == 75


def test_fully_paid_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, on_day(100)) == 0


def test_rounds_half_up(make_invoice, payment):
    inv = make_invoice(payments=[payment(10300)])   # 100 left: 1.5 cents
    assert late_fee(inv, on_day(16)) == 2


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as exc:
        late_fee(make_invoice(due=None), on_day(100))
    assert exc.value.code == "late_fee.no_due_date"


def test_no_due_date_raises_even_when_not_late(make_invoice):
    with pytest.raises(InvoiceError):
        late_fee(make_invoice(due=None), date(2026, 1, 1))
