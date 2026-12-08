from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)  # make_invoice default; total is 10400 (104.00)


def days_late(n):
    return DUE + timedelta(days=n)


def test_no_fee_within_grace(make_invoice):
    assert late_fee(make_invoice(), days_late(-1)) == 0
    assert late_fee(make_invoice(), days_late(0)) == 0
    assert late_fee(make_invoice(), days_late(15)) == 0


@pytest.mark.parametrize("n,fee", [
    (16, 156),    # first started period: 1.5% of 10400
    (45, 156),    # still inside the first 30-day period
    (46, 312),    # second period starts
])
def test_periods(make_invoice, n, fee):
    assert late_fee(make_invoice(), days_late(n)) == fee


def test_cap_at_ten_percent(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, days_late(195)) == 936   # 6 periods = 9%, under cap
    assert late_fee(inv, days_late(196)) == 1040  # 7 periods = 10.5%, capped at 10%
    assert late_fee(inv, days_late(400)) == 1040


def test_fee_uses_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(300)])   # outstanding 10100
    assert late_fee(inv, days_late(16)) == 152    # 151.5 rounds half up


def test_paid_invoice_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, days_late(100)) == 0


def test_no_due_date_raises(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), days_late(100))
    assert e.value.code == "late_fee.no_due_date"
