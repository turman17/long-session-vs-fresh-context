from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)  # make_invoice default; total is 10400 cents


@pytest.mark.parametrize("days,fee", [
    (-5, 0),
    (0, 0),
    (15, 0),       # last day of grace
    (16, 156),     # 1st period: 1.5% of 10400
    (45, 156),     # last day of 1st period
    (46, 312),     # 2nd period: 3%
    (76, 468),     # 3rd period: 4.5%
    (15 + 30 * 6, 936),   # 6th period: 9%
    (15 + 30 * 6 + 1, 1040),  # 7th period would be 10.5%, capped at 10%
    (1000, 1040),
])
def test_late_fee_periods(make_invoice, days, fee):
    inv = make_invoice()
    assert late_fee(inv, DUE + timedelta(days=days)) == fee


def test_fee_is_on_outstanding(make_invoice, payment):
    inv = make_invoice(payments=[payment(4400)])  # 6000 left
    assert late_fee(inv, DUE + timedelta(days=16)) == 90


def test_fee_zero_when_paid(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, DUE + timedelta(days=100)) == 0


def test_no_due_date_raises(make_invoice):
    inv = make_invoice(due=None)
    with pytest.raises(InvoiceError) as e:
        late_fee(inv, DUE)
    assert e.value.code == "late_fee.no_due_date"
