from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)   # make_invoice default; total is 10400 (10000 + 4% NY tax)


def on(days_after_due):
    return DUE + timedelta(days=days_after_due)


def test_no_due_date_raises(make_invoice):
    with pytest.raises(InvoiceError) as exc:
        late_fee(make_invoice(due=None), on(100))
    assert exc.value.code == "late_fee.no_due_date"


@pytest.mark.parametrize("days", [-10, 0, 1, 15])
def test_no_fee_within_grace(make_invoice, days):
    assert late_fee(make_invoice(), on(days)) == 0


def test_first_period_starts_after_grace(make_invoice):
    assert late_fee(make_invoice(), on(16)) == 156   # 1.5% of 10400


def test_first_period_lasts_30_days(make_invoice):
    assert late_fee(make_invoice(), on(45)) == 156
    assert late_fee(make_invoice(), on(46)) == 312   # second period started


def test_cap_at_ten_percent(make_invoice):
    assert late_fee(make_invoice(), on(15 + 30 * 6)) == 936    # 6 periods = 9%
    assert late_fee(make_invoice(), on(15 + 30 * 6 + 1)) == 1040   # 7th would be 10.5%
    assert late_fee(make_invoice(), on(3650)) == 1040


def test_based_on_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(5400)])   # 5000 outstanding
    assert late_fee(inv, on(16)) == 75


def test_fully_paid_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, on(100)) == 0


def test_rounds_half_up(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400 - 3300)])   # 3300 outstanding
    assert late_fee(inv, on(16)) == 50   # 49.5 -> 50
