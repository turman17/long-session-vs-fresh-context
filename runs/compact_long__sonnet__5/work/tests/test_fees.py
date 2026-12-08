from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee
from invoicer.models import LineItem

DUE = date(2026, 3, 1)  # default invoice: total 10400 cents


@pytest.mark.parametrize("days,fee", [
    (-5, 0),     # not due yet
    (0, 0),
    (15, 0),     # last day of grace
    (16, 156),   # first started period: 1.5% of 10400
    (45, 156),   # still period 1
    (46, 312),   # period 2: 3%
    (16 + 30 * 5, 936),   # period 6: 9%
    (16 + 30 * 6, 1040),  # period 7: 10.5% -> capped at 10%
    (1000, 1040),
])
def test_late_fee_schedule(make_invoice, days, fee):
    assert late_fee(make_invoice(), DUE + timedelta(days=days)) == fee


def test_fee_on_outstanding_amount(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])  # outstanding 6400
    assert late_fee(inv, DUE + timedelta(days=20)) == 96


def test_fee_zero_when_paid(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, DUE + timedelta(days=100)) == 0


def test_fee_rounds_half_up(make_invoice):
    inv = make_invoice(lines=[LineItem("SKU-1", "Item", 1, 10100, 0)])
    # total 10504 -> 1.5% = 157.56 -> 158
    assert late_fee(inv, DUE + timedelta(days=20)) == 158


def test_no_due_date_raises(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), DUE)
    assert e.value.code == "late_fee.no_due_date"

