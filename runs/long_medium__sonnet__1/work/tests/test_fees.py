from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)   # make_invoice default; total is 10400 cents


def on(days_after_due):
    return DUE + timedelta(days=days_after_due)


def test_no_due_date_is_an_error(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), on(100))
    assert e.value.code == "late_fee.no_due_date"


@pytest.mark.parametrize("days", [-10, 0, 1, 15])
def test_no_fee_within_grace(make_invoice, days):
    assert late_fee(make_invoice(), on(days)) == 0


def test_first_period_starts_after_grace(make_invoice):
    assert late_fee(make_invoice(), on(16)) == 156    # 1.5% of 10400


def test_period_boundaries(make_invoice):
    assert late_fee(make_invoice(), on(45)) == 156    # 30 days past grace: still period 1
    assert late_fee(make_invoice(), on(46)) == 312    # period 2: 3%
    assert late_fee(make_invoice(), on(76)) == 468    # period 3: 4.5%


def test_capped_at_ten_percent(make_invoice):
    assert late_fee(make_invoice(), on(15 + 30 * 6)) == 936     # 6 periods: 9%
    assert late_fee(make_invoice(), on(15 + 30 * 6 + 1)) == 1040  # 7 periods: capped
    assert late_fee(make_invoice(), on(3000)) == 1040


def test_based_on_outstanding_amount(make_invoice, payment):
    inv = make_invoice(payments=[payment(4400)])   # 6000 left
    assert late_fee(inv, on(16)) == 90
    assert late_fee(inv, on(3000)) == 600


def test_fully_paid_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, on(3000)) == 0
