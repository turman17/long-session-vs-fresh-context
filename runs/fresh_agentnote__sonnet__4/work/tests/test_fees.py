from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)
TOTAL = 10400


def at(days):
    return DUE + timedelta(days=days)


@pytest.mark.parametrize("days,bp", [
    (-5, 0), (0, 0), (15, 0),
    (16, 150), (45, 150),
    (46, 300), (75, 300), (76, 450),
])
def test_period_boundaries(make_invoice, days, bp):
    assert late_fee(make_invoice(), at(days)) == TOTAL * bp // 10_000 + (1 if TOTAL * bp % 10_000 >= 5_000 else 0)


def test_cap_reached_at_seven_periods(make_invoice):
    # 6 periods = 900 bp; 7 periods = 1050 bp -> capped to 1000 bp
    assert late_fee(make_invoice(), at(15 + 180)) == 936
    assert late_fee(make_invoice(), at(15 + 181)) == 1040
    assert late_fee(make_invoice(), at(15 + 210)) == 1040
    assert late_fee(make_invoice(), at(2000)) == 1040


def test_uses_outstanding_amount(make_invoice, payment):
    inv = make_invoice(payments=[payment(4400)])
    assert late_fee(inv, at(16)) == 90  # 1.5% of 6000


def test_fully_paid_is_zero(make_invoice, payment):
    assert late_fee(make_invoice(payments=[payment(TOTAL)]), at(100)) == 0


def test_rounds_half_up(make_invoice, payment):
    # outstanding 1000 -> 15.0; outstanding 1033 -> 15.495 -> 15; 1034 -> 15.51 -> 16
    assert late_fee(make_invoice(payments=[payment(TOTAL - 1033)]), at(16)) == 15
    assert late_fee(make_invoice(payments=[payment(TOTAL - 1034)]), at(16)) == 16


def test_missing_due_date_raises(make_invoice):
    inv = make_invoice(due=None)
    with pytest.raises(InvoiceError) as e:
        late_fee(inv, at(100))
    assert e.value.code == "late_fee.no_due_date"
    assert e.value.detail == inv.number
