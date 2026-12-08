from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)


def at(days):
    return DUE + timedelta(days=days)


# Default invoice total is 10400.
@pytest.mark.parametrize(
    "days, expected",
    [
        (-5, 0),
        (0, 0),
        (15, 0),
        (16, 156),   # 150 bp
        (45, 156),
        (46, 312),   # 300 bp
        (75, 312),
        (76, 468),   # 450 bp
    ],
)
def test_period_boundaries(make_invoice, days, expected):
    assert late_fee(make_invoice(), at(days)) == expected


@pytest.mark.parametrize("days", [196, 225, 226, 1000])
def test_cap(make_invoice, days):
    # 7 periods would be 1050 bp; capped to 1000 bp of 10400.
    assert late_fee(make_invoice(), at(days)) == 1040


def test_just_below_cap(make_invoice):
    # 6 periods = 900 bp
    assert late_fee(make_invoice(), at(195)) == 936


def test_uses_outstanding(make_invoice, payment):
    inv = make_invoice(payments=[payment(4400)])
    assert late_fee(inv, at(16)) == 90  # 150 bp of 6000


def test_fully_paid(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, at(100)) == 0


def test_no_due_date(make_invoice):
    inv = make_invoice(due=None)
    with pytest.raises(InvoiceError) as e:
        late_fee(inv, at(100))
    assert e.value.code == "late_fee.no_due_date"
    assert e.value.detail == inv.number
