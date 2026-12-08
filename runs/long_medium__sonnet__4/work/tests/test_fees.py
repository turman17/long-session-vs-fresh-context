from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee
from invoicer.models import LineItem

DUE = date(2026, 3, 1)   # make_invoice default; total is 10400 cents


@pytest.mark.parametrize("days_late,fee", [
    (-5, 0),      # not due yet
    (0, 0),
    (15, 0),      # last day of grace
    (16, 156),    # first started period: 1.5% of 10400
    (45, 156),    # end of first period
    (46, 312),    # second period started: 3%
    (76, 468),    # third: 4.5%
    (15 + 6 * 30, 936),    # sixth: 9%
    (15 + 6 * 30 + 1, 1040),   # seventh would be 10.5%, capped at 10%
    (1000, 1040),
])
def test_late_fee_schedule(make_invoice, days_late, fee):
    assert late_fee(make_invoice(), DUE + timedelta(days=days_late)) == fee


def test_fee_is_on_outstanding_amount(make_invoice, payment):
    inv = make_invoice(payments=[payment(4400)])   # 6000 left
    assert late_fee(inv, DUE + timedelta(days=16)) == 90


def test_paid_invoice_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, DUE + timedelta(days=400)) == 0


def test_rounds_half_up(make_invoice):
    inv = make_invoice(lines=[LineItem("SKU-1", "Widget", 1, 10100, 0)])   # total 10504
    assert late_fee(inv, DUE + timedelta(days=16)) == 158   # 157.56


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), date(2026, 6, 1))
    assert e.value.code == "late_fee.no_due_date"
