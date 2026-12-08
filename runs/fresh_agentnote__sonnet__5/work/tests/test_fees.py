from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)


def at(days):
    return DUE + timedelta(days=days)


def test_not_late_or_in_grace_is_zero(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, at(-5)) == 0
    assert late_fee(inv, at(15)) == 0


@pytest.mark.parametrize("days,bp", [(16, 150), (45, 150), (46, 300), (75, 300), (76, 450)])
def test_period_boundaries(make_invoice, days, bp):
    # default invoice total is 10400
    assert late_fee(make_invoice(), at(days)) == 10400 * bp // 10000


def test_cap(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, at(15 + 30 * 6)) == 936  # 6 periods, 900 bp, under the cap
    assert late_fee(inv, at(15 + 30 * 7)) == 1040  # 7 periods, 1050 bp, capped to 1000
    assert late_fee(inv, at(1000)) == 1040


def test_uses_outstanding(make_invoice, payment):
    inv = make_invoice(payments=[payment(4400)])
    assert late_fee(inv, at(16)) == 90  # 6000 * 1.5%


def test_fully_paid_is_zero(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, at(100)) == 0


def test_no_due_date_raises(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), at(100))
    assert e.value.code == "late_fee.no_due_date"
