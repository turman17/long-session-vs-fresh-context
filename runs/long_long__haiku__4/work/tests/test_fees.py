from datetime import date

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)   # make_invoice total is 10400 cents


def test_no_due_date_raises(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), date(2026, 4, 1))
    assert e.value.code == "late_fee.no_due_date"


def test_no_fee_before_due_or_within_grace(make_invoice):
    inv = make_invoice(due=DUE)
    assert late_fee(inv, date(2026, 2, 20)) == 0
    assert late_fee(inv, DUE) == 0
    assert late_fee(inv, date(2026, 3, 16)) == 0   # 15 days late: still in grace


def test_first_period_after_grace(make_invoice):
    # 16 days late = 1 day past grace = 1 started period: 1.5% of 10400
    assert late_fee(make_invoice(due=DUE), date(2026, 3, 17)) == 156


def test_fee_stays_flat_within_a_period(make_invoice):
    # 45 days late = 30 days past grace = exactly 1 period
    assert late_fee(make_invoice(due=DUE), date(2026, 4, 15)) == 156


def test_next_period_starts_a_new_charge(make_invoice):
    # 46 days late = 31 days past grace = 2 started periods
    assert late_fee(make_invoice(due=DUE), date(2026, 4, 16)) == 312


def test_capped_at_ten_percent(make_invoice):
    # 282 days late = 267 days past grace = 9 periods = 13.5%, capped at 10%
    assert late_fee(make_invoice(due=DUE), date(2026, 12, 8)) == 1040


def test_fee_is_on_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(due=DUE, payments=[payment(4000)])   # outstanding 6400
    assert late_fee(inv, date(2026, 3, 17)) == 96           # 1.5% of 6400


def test_fully_paid_has_no_fee(make_invoice, payment):
    inv = make_invoice(due=DUE, payments=[payment(10400)])
    assert late_fee(inv, date(2026, 12, 8)) == 0
