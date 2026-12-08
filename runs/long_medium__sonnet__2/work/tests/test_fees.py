from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee
from invoicer.models import LineItem

DUE = date(2026, 3, 1)   # make_invoice default; total is 10400 cents


def test_no_fee_before_due_and_within_grace(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, DUE - timedelta(days=5)) == 0
    assert late_fee(inv, DUE) == 0
    assert late_fee(inv, DUE + timedelta(days=15)) == 0


def test_first_period_starts_after_grace(make_invoice):
    # 16 days late -> 1 started period -> 1.5% of 10400 = 156
    assert late_fee(make_invoice(), DUE + timedelta(days=16)) == 156
    assert late_fee(make_invoice(), DUE + timedelta(days=45)) == 156


def test_each_started_period_adds_rate(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, DUE + timedelta(days=46)) == 312    # 3.0%
    assert late_fee(inv, DUE + timedelta(days=76)) == 468    # 4.5%


def test_capped_at_ten_percent(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, DUE + timedelta(days=15 + 6 * 30)) == 936     # 9.0%
    assert late_fee(inv, DUE + timedelta(days=15 + 6 * 30 + 1)) == 1040  # cap
    assert late_fee(inv, DUE + timedelta(days=3650)) == 1040


def test_fee_is_on_outstanding_amount(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])   # 6400 outstanding
    assert late_fee(inv, DUE + timedelta(days=16)) == 96


def test_nothing_outstanding_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, DUE + timedelta(days=400)) == 0


def test_rounds_half_up(make_invoice):
    # 9904 + 4% tax (396) = 10300; 1.5% of that is 154.5 -> 155
    inv = make_invoice(lines=[LineItem("SKU-1", "x", 1, 9904, 0)])
    assert late_fee(inv, DUE + timedelta(days=16)) == 155


def test_no_due_date_is_an_error(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), DUE)
    assert e.value.code == "late_fee.no_due_date"
