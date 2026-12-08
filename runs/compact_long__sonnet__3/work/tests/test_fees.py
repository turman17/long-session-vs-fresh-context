from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)  # make_invoice default; total is 10400 cents


def on(days):
    return DUE + timedelta(days=days)


@pytest.mark.parametrize("days", [-5, 0, 1, 15])
def test_no_fee_within_grace(make_invoice, days):
    assert late_fee(make_invoice(), on(days)) == 0


def test_first_period_starts_after_grace(make_invoice):
    assert late_fee(make_invoice(), on(16)) == 156    # 1.5% of 10400
    assert late_fee(make_invoice(), on(45)) == 156    # 30 days past grace, still period 1


def test_second_period_starts_day_after(make_invoice):
    assert late_fee(make_invoice(), on(46)) == 312    # 3.0%


def test_cap_at_ten_percent(make_invoice):
    assert late_fee(make_invoice(), on(15 + 30 * 6)) == 936    # 6 periods = 9%
    assert late_fee(make_invoice(), on(15 + 30 * 6 + 1)) == 1040   # 7 periods = 10.5% -> 10%
    assert late_fee(make_invoice(), on(1000)) == 1040


def test_base_is_outstanding(make_invoice, payment):
    inv = make_invoice(payments=[payment(4400)])   # 6000 left
    assert late_fee(inv, on(16)) == 90


def test_fully_paid_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, on(100)) == 0


def test_rounds_half_up(make_invoice):
    inv = make_invoice(lines=[])  # build 101 cents outstanding via a line below
    from invoicer.models import LineItem
    inv.lines = [LineItem("SKU-1", "Widget", 1, 101, 0)]
    inv.region = "US-NY"
    # total = 101 + 4 (4% of 101 = 4.04) = 105; 1.5% = 1.575 -> 2
    assert late_fee(inv, on(16)) == 2


def test_no_due_date_raises(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), on(100))
    assert e.value.code == "late_fee.no_due_date"
