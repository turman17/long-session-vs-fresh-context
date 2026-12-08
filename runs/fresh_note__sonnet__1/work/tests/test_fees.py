from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee
from invoicer.models import LineItem

DUE = date(2026, 3, 1)  # fixture invoice: outstanding 10400 without payments


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), DUE)
    assert e.value.code == "late_fee.no_due_date"


@pytest.mark.parametrize("days", [-5, 0, 1, 15])
def test_within_grace(make_invoice, days):
    assert late_fee(make_invoice(), DUE + timedelta(days=days)) == 0


@pytest.mark.parametrize(
    "days,fee",
    [
        (16, 156),    # first started period: 1.5% of 10400
        (45, 156),    # last day of first period
        (46, 312),    # second period started
        (75, 312),
        (76, 468),
        (15 + 30 * 6, 936),   # 9%
        (15 + 30 * 6 + 1, 1040),  # 10.5% capped to 10%
        (1000, 1040),
    ],
)
def test_periods_and_cap(make_invoice, days, fee):
    assert late_fee(make_invoice(), DUE + timedelta(days=days)) == fee


def test_uses_outstanding(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])  # outstanding 6400
    assert late_fee(inv, DUE + timedelta(days=16)) == 96


def test_fully_paid(make_invoice, payment):
    inv = make_invoice(payments=[payment(20000)])
    assert late_fee(inv, DUE + timedelta(days=100)) == 0


def test_rounds_half_up(make_invoice):
    # US-OR has no tax: outstanding 10300, 1.5% = 154.5 -> 155
    inv = make_invoice(lines=[LineItem("SKU-1", "Widget", 1, 10300, 0)], region="US-OR")
    assert late_fee(inv, DUE + timedelta(days=16)) == 155
