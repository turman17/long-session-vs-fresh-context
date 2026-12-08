from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee
from invoicer.models import LineItem

DUE = date(2026, 3, 1)   # make_invoice default; total is 10000 + 4% NY tax = 10400


def on(days_after_due):
    return DUE + timedelta(days=days_after_due)


@pytest.mark.parametrize("days", [-10, 0, 15])
def test_no_fee_within_grace(make_invoice, days):
    assert late_fee(make_invoice(), on(days)) == 0


@pytest.mark.parametrize("days,fee", [
    (16, 156),     # first started period: 1.5% of 10400
    (45, 156),     # still the first period
    (46, 312),     # second period: 3%
    (75, 312),
    (76, 468),     # third: 4.5%
])
def test_fee_per_started_period(make_invoice, days, fee):
    assert late_fee(make_invoice(), on(days)) == fee


def test_cap_at_ten_percent(make_invoice):
    # 7 periods would be 10.5%, so it is capped at 10% of 10400
    assert late_fee(make_invoice(), on(15 + 7 * 30)) == 1040
    assert late_fee(make_invoice(), on(1000)) == 1040


def test_fee_is_on_outstanding_amount(make_invoice, payment):
    inv = make_invoice(payments=[payment(4400)])   # 6000 left
    assert late_fee(inv, on(16)) == 90


def test_fully_paid_invoice_owes_no_fee(make_invoice, payment):
    assert late_fee(make_invoice(payments=[payment(10400)]), on(100)) == 0


def test_rounds_half_up(make_invoice):
    inv = make_invoice(lines=[LineItem("SKU-1", "Widget", 1, 100, 0)], region="US-OR")   # no tax
    assert late_fee(inv, on(16)) == 2   # 1.5 cents -> 2


def test_no_due_date_raises(make_invoice):
    with pytest.raises(InvoiceError) as exc:
        late_fee(make_invoice(due=None), on(100))
    assert exc.value.code == "late_fee.no_due_date"
