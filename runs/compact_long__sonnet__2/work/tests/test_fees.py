from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)


def test_no_due_date_raises(make_invoice):
    inv = make_invoice(due=None)
    with pytest.raises(InvoiceError) as e:
        late_fee(inv, DUE)
    assert e.value.code == "late_fee.no_due_date"


@pytest.mark.parametrize("days", [-10, 0, 1, 15])
def test_no_fee_within_grace(make_invoice, days):
    assert late_fee(make_invoice(), DUE + timedelta(days=days)) == 0


# total is 10400 (2 x $50 + 4% tax)
@pytest.mark.parametrize("days,fee", [
    (16, 156),      # 1 period: 1.5%
    (45, 156),      # last day of period 1
    (46, 312),      # 2 periods: 3%
    (76, 468),      # 3 periods
    (15 + 7 * 30, 1040),       # 7 periods -> 10.5% capped at 10%
    (15 + 30 * 30, 1040),      # far past: still capped
])
def test_fee_by_period(make_invoice, days, fee):
    assert late_fee(make_invoice(), DUE + timedelta(days=days)) == fee


def test_fee_uses_outstanding(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])    # outstanding 6400
    assert late_fee(inv, DUE + timedelta(days=16)) == 96


def test_fully_paid_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, DUE + timedelta(days=100)) == 0


def test_rounds_half_up(make_invoice):
    inv = make_invoice()    # 10400 * 1.5% = 156 exactly; use 10100 for .5
    inv.lines[0] = inv.lines[0].__class__("SKU-1", "Widget", 1, 9712, 0)   # 9712 + 4% = 10100
    assert late_fee(inv, DUE + timedelta(days=16)) == 152    # 151.5 -> 152
