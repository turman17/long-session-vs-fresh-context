from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)   # make_invoice default; outstanding is 10400 cents


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), DUE)
    assert e.value.code == "late_fee.no_due_date"


@pytest.mark.parametrize("days", [-10, 0, 15])
def test_no_fee_within_grace(make_invoice, days):
    assert late_fee(make_invoice(), DUE + timedelta(days=days)) == 0


@pytest.mark.parametrize("days,fee", [
    (16, 156),      # first started period: 1.5% of 10400
    (45, 156),      # last day of the first period
    (46, 312),      # second period: 3%
    (76, 468),      # third period: 4.5%
    (15 + 30 * 6, 936),      # sixth period: 9%
    (15 + 30 * 7, 1040),     # seventh would be 10.5%, capped at 10%
    (3000, 1040),
])
def test_started_periods_and_cap(make_invoice, days, fee):
    assert late_fee(make_invoice(), DUE + timedelta(days=days)) == fee


def test_fee_is_on_outstanding(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])   # 6400 outstanding
    assert late_fee(inv, DUE + timedelta(days=16)) == 96


def test_paid_invoice_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, DUE + timedelta(days=100)) == 0
