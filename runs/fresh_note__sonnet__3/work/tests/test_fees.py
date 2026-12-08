from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)


def fee_at(make_invoice, days, **kw):
    return late_fee(make_invoice(**kw), DUE + timedelta(days=days))


@pytest.mark.parametrize("days", [-5, 0, 15])
def test_no_fee_within_grace(make_invoice, days):
    assert fee_at(make_invoice, days) == 0


def test_first_period_starts_after_grace(make_invoice):
    # total 10400 -> 1.5% = 156
    assert fee_at(make_invoice, 16) == 156
    assert fee_at(make_invoice, 45) == 156


def test_second_period(make_invoice):
    assert fee_at(make_invoice, 46) == 312


def test_cap_at_ten_percent(make_invoice):
    assert fee_at(make_invoice, 15 + 30 * 7) == 1040   # 7 periods = 10.5% -> capped
    assert fee_at(make_invoice, 1000) == 1040


def test_fee_uses_outstanding(make_invoice, payment):
    assert fee_at(make_invoice, 16, payments=[payment(4000)]) == 96  # 6400 * 1.5%


def test_paid_in_full_no_fee(make_invoice, payment):
    assert fee_at(make_invoice, 100, payments=[payment(20000)]) == 0


def test_rounds_half_up(make_invoice, payment):
    # outstanding 10 cents... 1.5% = 0.15 -> 0; outstanding 70 -> 1.05 -> 1; 110 -> 1.65 -> 2
    from invoicer.models import LineItem
    inv = make_invoice(lines=[LineItem("EDU-7", "Course", 1, 100, 0)])
    assert late_fee(inv, DUE + timedelta(days=16)) == 2  # 1.5 -> 2


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), DUE)
    assert e.value.code == "late_fee.no_due_date"
