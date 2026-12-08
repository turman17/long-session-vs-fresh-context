from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)


def at(days):
    return DUE + timedelta(days=days)


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), at(100))
    assert e.value.code == "late_fee.no_due_date"


@pytest.mark.parametrize("days", [-5, 0, 15])
def test_no_fee_within_grace(make_invoice, days):
    assert late_fee(make_invoice(), at(days)) == 0


def test_first_period_starts_day_16(make_invoice):
    # total 10400 -> 1.5% = 156
    assert late_fee(make_invoice(), at(16)) == 156


def test_period_boundaries(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, at(45)) == 156        # 30 days past grace: still period 1
    assert late_fee(inv, at(46)) == 312        # period 2
    assert late_fee(inv, at(75)) == 312
    assert late_fee(inv, at(76)) == 468        # period 3


def test_cap_at_ten_percent(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, at(15 + 30 * 7)) == 1040   # 7 periods = 10.5% -> capped
    assert late_fee(inv, at(1000)) == 1040


def test_uses_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])    # outstanding 6400
    assert late_fee(inv, at(16)) == 96


def test_paid_in_full_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, at(200)) == 0


def test_rounds_half_up(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400 - 100)])  # outstanding 100 -> 1.5 cents
    assert late_fee(inv, at(16)) == 2
