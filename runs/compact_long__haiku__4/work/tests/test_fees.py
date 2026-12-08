from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)


def days_after_due(n):
    return DUE + timedelta(days=n)


def test_no_fee_before_due(make_invoice):
    inv = make_invoice(due=DUE)
    assert late_fee(inv, days_after_due(-1)) == 0


@pytest.mark.parametrize("days", [0, 1, 15])
def test_no_fee_within_grace(make_invoice, days):
    inv = make_invoice(due=DUE)  # total 10400 (US-NY tax)
    assert late_fee(inv, days_after_due(days)) == 0


def test_first_fee_one_day_after_grace(make_invoice):
    inv = make_invoice(due=DUE)  # 10400 outstanding
    # 1.5% of 10400 = 156
    assert late_fee(inv, days_after_due(16)) == 156


def test_period_boundaries(make_invoice):
    inv = make_invoice(due=DUE)  # 10400 outstanding
    # 30 days past grace is still one started period; 31 starts the second
    assert late_fee(inv, days_after_due(15 + 30)) == 156
    assert late_fee(inv, days_after_due(15 + 31)) == 312


def test_cap_at_ten_percent(make_invoice):
    inv = make_invoice(due=DUE)  # 10400 outstanding, cap = 1040
    assert late_fee(inv, days_after_due(15 + 30 * 7)) == 1040   # 7 periods = 10.5%, capped
    assert late_fee(inv, days_after_due(15 + 30 * 12)) == 1040


def test_fee_uses_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(due=DUE, payments=[payment(4000)])  # outstanding 6400
    assert late_fee(inv, days_after_due(16)) == 96    # 1.5% of 6400


def test_paid_in_full_has_no_fee(make_invoice, payment):
    inv = make_invoice(due=DUE, payments=[payment(10400)])
    assert late_fee(inv, days_after_due(200)) == 0


def test_no_due_date_raises(make_invoice):
    inv = make_invoice(due=None)
    with pytest.raises(InvoiceError) as e:
        late_fee(inv, days_after_due(100))
    assert e.value.code == "late_fee.no_due_date"
