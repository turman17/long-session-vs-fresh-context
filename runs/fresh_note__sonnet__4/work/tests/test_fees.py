from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee
from invoicer.models import LineItem

DUE = date(2026, 3, 1)


def fee_at(make_invoice, days, **kw):
    return late_fee(make_invoice(**kw), DUE + timedelta(days=days))


# default invoice: total 10400


def test_no_fee_within_grace(make_invoice):
    assert fee_at(make_invoice, -5) == 0
    assert fee_at(make_invoice, 15) == 0


def test_first_period_starts_day_16(make_invoice):
    assert fee_at(make_invoice, 16) == 156  # 1.5% of 10400


def test_period_boundaries(make_invoice):
    assert fee_at(make_invoice, 45) == 156   # 30 days past grace: still 1 period
    assert fee_at(make_invoice, 46) == 312   # 2 periods


def test_cap_at_ten_percent(make_invoice):
    assert fee_at(make_invoice, 15 + 30 * 7) == 1040  # 7 periods = 10.5% -> capped
    assert fee_at(make_invoice, 15 + 30 * 6) == 936   # 9%
    assert fee_at(make_invoice, 1000) == 1040


def test_uses_outstanding(make_invoice, payment):
    assert fee_at(make_invoice, 16, payments=[payment(4000)]) == 96  # 1.5% of 6400


def test_fully_paid(make_invoice, payment):
    assert fee_at(make_invoice, 100, payments=[payment(20000)]) == 0


def test_rounds_half_up(make_invoice):
    inv = make_invoice(lines=[LineItem("EDU-7", "Course", 1, 1100, 0)])  # exempt: 1100 * 1.5% = 16.5
    assert late_fee(inv, DUE + timedelta(days=16)) == 17


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), DUE)
    assert e.value.code == "late_fee.no_due_date"
