from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)   # make_invoice default; invoice total is 10400 cents


def test_no_fee_on_or_before_due(make_invoice):
    assert late_fee(make_invoice(), DUE) == 0
    assert late_fee(make_invoice(), DUE - timedelta(days=5)) == 0


def test_grace_period_is_15_days(make_invoice):
    assert late_fee(make_invoice(), DUE + timedelta(days=15)) == 0


def test_first_started_period(make_invoice):
    # 16 days late: 1 day past grace -> 1 started period -> 1.5% of 10400
    assert late_fee(make_invoice(), DUE + timedelta(days=16)) == 156


def test_full_first_period_still_one(make_invoice):
    # 45 days late: 30 days past grace -> exactly 1 period
    assert late_fee(make_invoice(), DUE + timedelta(days=45)) == 156


def test_second_period_starts_after_30_days_past_grace(make_invoice):
    # 46 days late: 31 days past grace -> 2 periods -> 3%
    assert late_fee(make_invoice(), DUE + timedelta(days=46)) == 312


def test_cap_at_10_percent(make_invoice):
    assert late_fee(make_invoice(), DUE + timedelta(days=400)) == 1040


def test_fee_is_on_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])   # outstanding 6400
    assert late_fee(inv, DUE + timedelta(days=16)) == 96


def test_paid_in_full_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, DUE + timedelta(days=400)) == 0


def test_no_due_date_raises(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), date(2026, 4, 1))
    assert e.value.code == "late_fee.no_due_date"
