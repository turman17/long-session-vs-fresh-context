from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)  # make_invoice's default due date; invoice total is 10400


def days_after_due(n):
    return DUE + timedelta(days=n)


def test_no_fee_within_grace(make_invoice):
    assert late_fee(make_invoice(), days_after_due(15)) == 0


def test_first_started_period(make_invoice):
    assert late_fee(make_invoice(), days_after_due(16)) == 156  # 1.5% of 10400


def test_full_period_still_one_period(make_invoice):
    assert late_fee(make_invoice(), days_after_due(45)) == 156  # 30 days past grace


def test_next_started_period(make_invoice):
    assert late_fee(make_invoice(), days_after_due(46)) == 312  # 31 days past grace -> 2 periods


def test_capped_at_ten_percent(make_invoice):
    assert late_fee(make_invoice(), days_after_due(15 + 30 * 6)) == 936    # 9%, under cap
    assert late_fee(make_invoice(), days_after_due(15 + 30 * 7)) == 1040   # 10.5% -> capped
    assert late_fee(make_invoice(), days_after_due(400)) == 1040


def test_fee_uses_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])  # outstanding 6400
    assert late_fee(inv, days_after_due(16)) == 96


def test_paid_invoice_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, days_after_due(400)) == 0


def test_no_due_date_raises(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), days_after_due(400))
    assert e.value.code == "late_fee.no_due_date"
