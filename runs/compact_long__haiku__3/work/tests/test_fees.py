from datetime import timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee
from invoicer.models import LineItem


def test_no_fee_on_due_date_or_within_grace(make_invoice):
    inv = make_invoice()  # due 2026-03-01
    assert late_fee(inv, inv.due) == 0
    assert late_fee(inv, inv.due + timedelta(days=15)) == 0


def test_no_fee_when_not_yet_due(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, inv.due - timedelta(days=3)) == 0


def test_first_period_starts_after_grace(make_invoice):
    inv = make_invoice()  # total 10400
    assert late_fee(inv, inv.due + timedelta(days=16)) == 156   # 1.5%
    assert late_fee(inv, inv.due + timedelta(days=45)) == 156   # still period 1


def test_each_started_period_adds_1_5_percent(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, inv.due + timedelta(days=46)) == 312   # period 2
    assert late_fee(inv, inv.due + timedelta(days=75)) == 312   # 60 days after grace = exactly 2 periods
    assert late_fee(inv, inv.due + timedelta(days=76)) == 468   # period 3 starts


def test_rounds_half_up(make_invoice):
    inv = make_invoice(lines=[LineItem("EDU-1", "Course", 1, 10100, 0)])  # 101.00, exempt
    assert late_fee(inv, inv.due + timedelta(days=16)) == 152   # 151.5 -> 152


def test_cap_at_10_percent(make_invoice):
    inv = make_invoice()
    # 196 days late = 7 started periods = 10.5%, capped at 10%
    assert late_fee(inv, inv.due + timedelta(days=196)) == 1040
    assert late_fee(inv, inv.due + timedelta(days=400)) == 1040


def test_base_is_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])  # outstanding 6400
    assert late_fee(inv, inv.due + timedelta(days=16)) == 96


def test_paid_invoice_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, inv.due + timedelta(days=60)) == 0


def test_no_due_date_raises(make_invoice):
    inv = make_invoice(due=None)
    with pytest.raises(InvoiceError) as e:
        late_fee(inv, inv.issued)
    assert e.value.code == "late_fee.no_due_date"
