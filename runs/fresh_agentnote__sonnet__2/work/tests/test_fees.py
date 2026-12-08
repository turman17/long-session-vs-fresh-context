from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)


def fee_after(make_invoice, days, **kw):
    return late_fee(make_invoice(**kw), DUE + timedelta(days=days))


@pytest.mark.parametrize("days,bp", [
    (-5, 0), (0, 0), (15, 0),
    (16, 150), (45, 150),
    (46, 300), (75, 300), (76, 450),
])
def test_period_boundaries(make_invoice, days, bp):
    # default invoice outstanding is 10400
    assert fee_after(make_invoice, days) == 10400 * bp // 10000


def test_cap(make_invoice):
    # 7 periods = 1050 bp -> capped at 1000 bp; stays capped
    assert fee_after(make_invoice, 15 + 30 * 6 + 1) == 1040
    assert fee_after(make_invoice, 15 + 30 * 7) == 1040
    assert fee_after(make_invoice, 2000) == 1040


def test_uses_outstanding(make_invoice, payment):
    assert fee_after(make_invoice, 16, payments=[payment(4400)]) == 90  # 6000 * 1.5%


def test_fully_paid(make_invoice, payment):
    assert fee_after(make_invoice, 100, payments=[payment(10400)]) == 0


def test_rounds_half_up(make_invoice, payment):
    # outstanding 1 cent * 150bp = 0.015 -> 0; 100 cents -> 1.5 -> 2
    assert fee_after(make_invoice, 16, payments=[payment(10300)]) == 2


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), date(2026, 6, 1))
    assert e.value.code == "late_fee.no_due_date"
