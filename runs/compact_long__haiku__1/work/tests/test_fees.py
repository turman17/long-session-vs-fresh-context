from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee
from invoicer.models import LineItem

DUE = date(2026, 3, 1)


def test_no_fee_before_due(make_invoice):
    assert late_fee(make_invoice(due=DUE), DUE - timedelta(days=1)) == 0


@pytest.mark.parametrize("days", [0, 1, 15])
def test_no_fee_inside_grace(make_invoice, days):
    assert late_fee(make_invoice(due=DUE), DUE + timedelta(days=days)) == 0


def test_first_fee_day_is_day_16(make_invoice):
    inv = make_invoice(due=DUE)  # outstanding 10400
    assert late_fee(inv, DUE + timedelta(days=16)) == 156  # 1.5% of 10400


@pytest.mark.parametrize("days", [16, 30, 45])
def test_first_period_covers_days_16_to_45(make_invoice, days):
    inv = make_invoice(due=DUE)
    assert late_fee(inv, DUE + timedelta(days=days)) == 156


def test_second_period_starts_day_46(make_invoice):
    inv = make_invoice(due=DUE)
    assert late_fee(inv, DUE + timedelta(days=45)) == 156
    assert late_fee(inv, DUE + timedelta(days=46)) == 312  # 2 periods * 1.5%


def test_fee_capped_at_10_percent(make_invoice):
    inv = make_invoice(due=DUE)  # outstanding 10400, cap 1040
    assert late_fee(inv, DUE + timedelta(days=200)) == 1040


def test_fee_uses_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(due=DUE, payments=[payment(4400)])  # outstanding 6000
    assert late_fee(inv, DUE + timedelta(days=16)) == 90  # 1.5% of 6000


def test_no_fee_when_paid_in_full(make_invoice, payment):
    inv = make_invoice(due=DUE, payments=[payment(10400)])
    assert late_fee(inv, DUE + timedelta(days=200)) == 0


def test_fee_rounds_half_up(make_invoice):
    inv = make_invoice(due=DUE, lines=[LineItem("SKU-1", "Widget", 1, 100, 0)])  # outstanding 100
    assert late_fee(inv, DUE + timedelta(days=16)) == 2  # 1.5 cents -> 2


def test_no_due_date_raises(make_invoice):
    inv = make_invoice(due=None)
    with pytest.raises(InvoiceError) as e:
        late_fee(inv, DUE)
    assert e.value.code == "late_fee.no_due_date"
