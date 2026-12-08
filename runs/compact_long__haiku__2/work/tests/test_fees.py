from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee
from invoicer.models import LineItem

DUE = date(2026, 3, 1)  # make_invoice default; invoice total is 10400 (2 x $50 + 4% tax)


def test_no_fee_within_grace(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, DUE) == 0
    assert late_fee(inv, DUE + timedelta(days=15)) == 0


def test_first_day_after_grace_starts_a_period(make_invoice):
    inv = make_invoice()  # 16 days overdue -> 1 late day -> 1 period
    assert late_fee(inv, DUE + timedelta(days=16)) == 156  # 1.5% of 10400


def test_period_boundary(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, DUE + timedelta(days=45)) == 156  # 30 late days: still 1 period
    assert late_fee(inv, DUE + timedelta(days=46)) == 312  # 31 late days: 2 periods, 3%


def test_fee_capped_at_ten_percent(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, DUE + timedelta(days=365)) == 1040  # 12 periods would be 18%


def test_fee_uses_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])  # outstanding 6400
    assert late_fee(inv, DUE + timedelta(days=16)) == 96


def test_paid_invoice_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, DUE + timedelta(days=365)) == 0


def test_rounds_half_up(make_invoice):
    inv = make_invoice(lines=[LineItem("EDU-1", "Course", 1, 100, 0)])  # exempt, total 100
    assert late_fee(inv, DUE + timedelta(days=16)) == 2  # 1.5 cents -> 2


def test_no_due_date_raises(make_invoice):
    inv = make_invoice(due=None)
    with pytest.raises(InvoiceError) as e:
        late_fee(inv, DUE)
    assert e.value.code == "late_fee.no_due_date"
