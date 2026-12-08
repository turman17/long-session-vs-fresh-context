from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)


def at(days):
    return DUE + timedelta(days=days)


# default invoice: total 10400


@pytest.mark.parametrize("days, bp", [
    (-5, 0), (0, 0), (15, 0),
    (16, 150), (45, 150),
    (46, 300), (75, 300), (76, 450),
    (210, 1000),  # 7 periods = 1050 bp, capped
    (1000, 1000),
])
def test_periods_and_cap(make_invoice, days, bp):
    assert late_fee(make_invoice(), at(days)) == 10400 * bp // 10_000


def test_rounds_half_up(make_invoice, payment):
    inv = make_invoice(payments=[payment(9300)])  # 1100 outstanding * 1.5% = 16.5
    assert late_fee(inv, at(16)) == 17


def test_uses_outstanding(make_invoice, payment):
    inv = make_invoice(payments=[payment(4400)])
    assert late_fee(inv, at(16)) == 6000 * 150 // 10_000


def test_fully_paid(make_invoice, payment):
    assert late_fee(make_invoice(payments=[payment(10400)]), at(100)) == 0


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), at(100))
    assert e.value.code == "late_fee.no_due_date"
