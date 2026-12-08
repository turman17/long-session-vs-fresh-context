from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)


def days_after_due(n):
    return DUE + timedelta(days=n)


def test_no_fee_before_due(make_invoice):
    assert late_fee(make_invoice(), DUE) == 0


def test_no_fee_in_grace_period(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, days_after_due(1)) == 0
    assert late_fee(inv, days_after_due(15)) == 0


def test_first_fee_after_grace(make_invoice):
    # 10400 * 1.5% = 156
    assert late_fee(make_invoice(), days_after_due(16)) == 156


def test_one_period_covers_30_days_after_grace(make_invoice):
    assert late_fee(make_invoice(), days_after_due(45)) == 156


def test_partial_period_counts_as_started(make_invoice):
    # 31 days past grace is a second started period: 2 * 156
    assert late_fee(make_invoice(), days_after_due(46)) == 312


def test_fee_capped_at_ten_percent(make_invoice):
    # 10 periods would be 15% (1560); cap is 10% of 10400 = 1040
    assert late_fee(make_invoice(), days_after_due(300)) == 1040


def test_fee_uses_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])  # outstanding 6400
    assert late_fee(inv, days_after_due(16)) == 96


def test_no_fee_when_paid_in_full(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, days_after_due(100)) == 0


def test_rounds_half_up(make_invoice, payment):
    # outstanding 300 * 1.5% = 4.5 cents, rounds half up to 5
    inv = make_invoice(payments=[payment(10100)])
    assert late_fee(inv, days_after_due(16)) == 5


def test_no_due_date(make_invoice):
    inv = make_invoice(due=None)
    with pytest.raises(InvoiceError) as exc:
        late_fee(inv, days_after_due(100))
    assert exc.value.code == "late_fee.no_due_date"
