from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)   # make_invoice default


def days_late(n):
    return DUE + timedelta(days=n)


def test_no_fee_within_grace(make_invoice):
    assert late_fee(make_invoice(), days_late(0)) == 0
    assert late_fee(make_invoice(), days_late(15)) == 0


def test_no_fee_before_due(make_invoice):
    assert late_fee(make_invoice(), DUE - timedelta(days=3)) == 0


def test_first_period_starts_after_grace(make_invoice):
    # outstanding 10400 -> 1.5% = 156
    assert late_fee(make_invoice(), days_late(16)) == 156
    assert late_fee(make_invoice(), days_late(45)) == 156   # 30 days past grace


def test_started_period_counts(make_invoice):
    assert late_fee(make_invoice(), days_late(46)) == 312   # 31 days past grace -> 2 periods
    assert late_fee(make_invoice(), days_late(75)) == 312


def test_cap_is_ten_percent(make_invoice):
    assert late_fee(make_invoice(), days_late(15 + 30 * 6)) == 936    # 9%
    assert late_fee(make_invoice(), days_late(15 + 30 * 7)) == 1040   # 10.5% capped at 10%
    assert late_fee(make_invoice(), days_late(400)) == 1040


def test_based_on_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])   # outstanding 6400
    assert late_fee(inv, days_late(16)) == 96      # 1.5% of 6400


def test_paid_in_full_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, days_late(100)) == 0


def test_no_due_date_raises(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), days_late(100))
    assert e.value.code == "late_fee.no_due_date"
