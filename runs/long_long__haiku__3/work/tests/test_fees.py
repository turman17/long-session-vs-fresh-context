from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)  # make_invoice total is 10400 (2 x 5000 + 4% tax)


def days_after_due(n):
    return DUE + timedelta(days=n)


def test_no_fee_before_due_or_within_grace(make_invoice):
    inv = make_invoice(due=DUE)
    assert late_fee(inv, days_after_due(-1)) == 0
    assert late_fee(inv, days_after_due(15)) == 0


@pytest.mark.parametrize("days,fee", [
    (16, 156),    # first started period: 1.5% of 10400
    (45, 156),    # 30 days past grace, still one period
    (46, 312),    # second period starts: 3%
    (76, 468),    # third period: 4.5%
    (315, 1040),  # 10 periods would be 15%, capped at 10%
    (900, 1040),
])
def test_fee_steps_and_cap(make_invoice, days, fee):
    assert late_fee(make_invoice(due=DUE), days_after_due(days)) == fee


def test_fee_uses_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(due=DUE, payments=[payment(4000)])  # outstanding 6400
    assert late_fee(inv, days_after_due(16)) == 96


def test_rounds_half_up(make_invoice, payment):
    inv = make_invoice(due=DUE, payments=[payment(300)])  # outstanding 10100, 1.5% = 151.5
    assert late_fee(inv, days_after_due(16)) == 152


def test_paid_in_full_no_fee(make_invoice, payment):
    inv = make_invoice(due=DUE, payments=[payment(10400)])
    assert late_fee(inv, days_after_due(100)) == 0


def test_no_due_date_raises(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), date(2026, 4, 1))
    assert e.value.code == "late_fee.no_due_date"
