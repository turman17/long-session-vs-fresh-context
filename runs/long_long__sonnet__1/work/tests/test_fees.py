from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)   # make_invoice default; invoice total is 10400 cents


def days_late(n):
    return DUE + timedelta(days=n)


@pytest.mark.parametrize("n", [-10, 0, 1, 15])
def test_no_fee_within_grace(make_invoice, n):
    assert late_fee(make_invoice(), days_late(n)) == 0


def test_first_period(make_invoice):
    assert late_fee(make_invoice(), days_late(16)) == 156    # 1.5% of 10400
    assert late_fee(make_invoice(), days_late(45)) == 156    # 30 days past grace, still period 1


def test_started_period_counts_in_full(make_invoice):
    assert late_fee(make_invoice(), days_late(46)) == 312    # 2 periods
    assert late_fee(make_invoice(), days_late(76)) == 468    # 3 periods


def test_cap_is_ten_percent(make_invoice):
    assert late_fee(make_invoice(), days_late(15 + 30 * 6)) == 936    # 6 periods = 9%
    assert late_fee(make_invoice(), days_late(15 + 30 * 7)) == 1040   # 7 periods = 10.5% -> capped
    assert late_fee(make_invoice(), days_late(15 + 30 * 40)) == 1040


def test_fee_is_on_outstanding(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])
    assert late_fee(inv, days_late(16)) == 96                # 1.5% of 6400


def test_fully_paid_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, days_late(200)) == 0


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), days_late(30))
    assert e.value.code == "late_fee.no_due_date"
