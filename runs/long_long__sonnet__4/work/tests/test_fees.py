from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee
from invoicer.models import LineItem

DUE = date(2026, 3, 1)    # make_invoice default; total is 10400 cents


@pytest.mark.parametrize("days_late,expected", [
    (-5, 0),
    (0, 0),
    (15, 0),        # last day of grace
    (16, 156),      # first started period: 1.5% of 10400
    (45, 156),      # last day of the first period
    (46, 312),      # second period: 3%
    (166, 936),     # sixth period: 9%
    (196, 1040),    # seventh period would be 10.5%, capped at 10%
    (1000, 1040),   # stays capped
])
def test_late_fee_periods(make_invoice, days_late, expected):
    assert late_fee(make_invoice(), DUE + timedelta(days=days_late)) == expected


def test_fee_is_on_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])    # 6400 still owed
    assert late_fee(inv, DUE + timedelta(days=16)) == 96


def test_fully_paid_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, DUE + timedelta(days=100)) == 0


def test_rounds_half_up(make_invoice):
    inv = make_invoice(lines=[LineItem("EDU-1", "Course", 1, 10100, 0)])    # exempt: total 10100
    assert late_fee(inv, DUE + timedelta(days=16)) == 152                  # 151.5 -> 152


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), date(2026, 6, 1))
    assert e.value.code == "late_fee.no_due_date"
