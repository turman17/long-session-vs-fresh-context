from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)   # make_invoice total is 10400 cents


def days_after_due(n: int) -> date:
    return DUE + timedelta(days=n)


@pytest.mark.parametrize("days,fee", [
    (-5, 0),
    (0, 0),
    (15, 0),     # last day of grace
    (16, 156),   # first started period: 1.5% of 10400
    (45, 156),   # 30 days after grace ends
    (46, 312),   # second started period
    (75, 312),
    (76, 468),
])
def test_fee_by_days_late(make_invoice, days, fee):
    assert late_fee(make_invoice(due=DUE), days_after_due(days)) == fee


def test_cap_at_ten_percent(make_invoice):
    assert late_fee(make_invoice(due=DUE), days_after_due(15 + 30 * 7)) == 1040   # 7 periods would be 10.5%
    assert late_fee(make_invoice(due=DUE), days_after_due(400)) == 1040


def test_fee_uses_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(due=DUE, payments=[payment(4000)])
    assert late_fee(inv, days_after_due(16)) == 96   # 1.5% of 6400


def test_fully_paid_no_fee(make_invoice, payment):
    inv = make_invoice(due=DUE, payments=[payment(10400)])
    assert late_fee(inv, days_after_due(200)) == 0


def test_half_cent_rounds_up(make_invoice, payment):
    inv = make_invoice(due=DUE, payments=[payment(10300)])   # outstanding 100 cents
    assert late_fee(inv, days_after_due(16)) == 2            # 1.5 cents -> 2


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), date(2026, 4, 1))
    assert e.value.code == "late_fee.no_due_date"
