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
    inv = make_invoice()
    assert late_fee(inv, DUE + timedelta(days=16)) == 156    # 1.5% of 10400
    assert late_fee(inv, DUE + timedelta(days=45)) == 156    # 30th day of period 1


def test_each_started_period_adds_one_and_a_half_percent(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, DUE + timedelta(days=46)) == 312    # period 2, 3%
    assert late_fee(inv, DUE + timedelta(days=76)) == 468    # period 3, 4.5%


def test_capped_at_ten_percent(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, DUE + timedelta(days=15 + 6 * 30)) == 936      # period 6, 9%
    assert late_fee(inv, DUE + timedelta(days=15 + 6 * 30 + 1)) == 1040  # period 7 -> capped at 10%
    assert late_fee(inv, DUE + timedelta(days=2000)) == 1040


def test_fee_is_on_outstanding_amount(make_invoice, payment):
    inv = make_invoice(payments=[payment(4400)])   # 6000 left
    assert late_fee(inv, DUE + timedelta(days=16)) == 90
    inv.payments.append(payment(9999))
    assert late_fee(inv, DUE + timedelta(days=100)) == 0


def test_rounds_half_up(make_invoice):
    # $3.00 in a 0% region: 1.5% is 4.5 cents, which rounds up to 5 (banker's would give 4)
    inv = make_invoice(lines=[LineItem("SKU-1", "Widget", 1, 300, 0)], region="US-OR")
    assert late_fee(inv, DUE + timedelta(days=16)) == 5


def test_nothing_owed_no_fee(make_invoice):
    inv = make_invoice(lines=[])
    assert late_fee(inv, DUE + timedelta(days=100)) == 0


def test_no_due_date_is_a_bug(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), DUE)
    assert e.value.code == "late_fee.no_due_date"
