from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

# make_invoice() defaults: due 2026-03-01, total 10400 cents (10000 + 4% tax).
DUE = date(2026, 3, 1)


def days_late(n):
    return DUE + timedelta(days=n)


@pytest.mark.parametrize("n", [-5, 0, 15])
def test_no_fee_within_grace(make_invoice, n):
    assert late_fee(make_invoice(), days_late(n)) == 0


def test_first_period_after_grace(make_invoice):
    assert late_fee(make_invoice(), days_late(16)) == 156  # 1.5% of 10400


def test_started_periods_are_counted(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, days_late(45)) == 156   # 30 days past grace: one full period
    assert late_fee(inv, days_late(46)) == 312   # 31 days past grace: second period started


def test_cap_at_ten_percent(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, days_late(195)) == 936    # 6 periods = 9%
    assert late_fee(inv, days_late(196)) == 1040   # 7 periods = 10.5%, capped at 10%
    assert late_fee(inv, days_late(400)) == 1040


def test_fee_uses_outstanding_balance(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])
    assert late_fee(inv, days_late(16)) == 96  # 1.5% of 6400


def test_paid_invoice_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, days_late(100)) == 0


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), days_late(100))
    assert e.value.code == "late_fee.no_due_date"
