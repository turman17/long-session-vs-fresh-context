from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)   # make_invoice default; invoice total is 10400


def on(days_late):
    return DUE + timedelta(days=days_late)


@pytest.mark.parametrize("days_late", [-10, 0, 15])
def test_no_fee_within_grace(make_invoice, days_late):
    assert late_fee(make_invoice(), on(days_late)) == 0


@pytest.mark.parametrize("days_late,fee", [
    (16, 156),    # first started period: 1.5% of 10400
    (45, 156),    # still the first period
    (46, 312),    # second period started: 3%
    (76, 468),    # third: 4.5%
])
def test_started_periods(make_invoice, days_late, fee):
    assert late_fee(make_invoice(), on(days_late)) == fee


def test_capped_at_ten_percent(make_invoice):
    assert late_fee(make_invoice(), on(15 + 6 * 30)) == 936     # 6 periods = 9%
    assert late_fee(make_invoice(), on(15 + 6 * 30 + 1)) == 1040    # 7th would be 10.5%, capped at 10%
    assert late_fee(make_invoice(), on(5000)) == 1040


def test_fee_is_on_outstanding_amount(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])   # 6400 left
    assert late_fee(inv, on(16)) == 96


def test_fully_paid_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, on(200)) == 0


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), on(100))
    assert e.value.code == "late_fee.no_due_date"
