from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)  # default due date in make_invoice; outstanding is 10400 cents


def days_after_due(n):
    return DUE + timedelta(days=n)


@pytest.mark.parametrize("days,fee", [
    (-3, 0),      # not due yet
    (0, 0),       # due today
    (15, 0),      # end of grace period
    (16, 156),    # first started period: 1.5% of 10400
    (45, 156),    # still inside the first 30-day period
    (46, 312),    # second period started
    (75, 312),    # 60 days past grace = exactly two periods
    (76, 468),    # third period started
])
def test_fee_by_days_overdue(make_invoice, days, fee):
    inv = make_invoice()
    assert late_fee(inv, days_after_due(days)) == fee


def test_cap_at_ten_percent(make_invoice):
    inv = make_invoice()
    # 6 periods = 9% -> under the cap
    assert late_fee(inv, days_after_due(15 + 6 * 30 - 29)) == 936
    # 7 periods would be 10.5% -> capped at 10% = 1040
    assert late_fee(inv, days_after_due(15 + 7 * 30 - 29)) == 1040
    assert late_fee(inv, days_after_due(400)) == 1040


def test_fee_uses_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])  # outstanding 6400
    assert late_fee(inv, days_after_due(16)) == 96


def test_rounds_half_up(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400 - 3333)])  # outstanding 3333
    # 3333 * 1.5% = 49.995 -> 50
    assert late_fee(inv, days_after_due(16)) == 50


def test_paid_invoice_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, days_after_due(100)) == 0


def test_no_due_date_raises(make_invoice):
    inv = make_invoice(due=None)
    with pytest.raises(InvoiceError) as e:
        late_fee(inv, date(2026, 6, 1))
    assert e.value.code == "late_fee.no_due_date"
