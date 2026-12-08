from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

# make_invoice default: 2 x $50.00 in US-NY with 4% tax = $104.00 (10400 cents), due 2026-03-01


def days_after_due(make_invoice, days, **kwargs):
    inv = make_invoice(**kwargs)
    return late_fee(inv, inv.due + timedelta(days=days))


@pytest.mark.parametrize("days", [-10, 0, 1, 15])
def test_no_fee_within_grace(make_invoice, days):
    assert days_after_due(make_invoice, days) == 0


def test_first_fee_day_is_16(make_invoice):
    assert days_after_due(make_invoice, 16) == 156   # 1.5% of 10400


def test_one_period_covers_days_16_to_45(make_invoice):
    assert days_after_due(make_invoice, 45) == 156


def test_started_period_counts(make_invoice):
    assert days_after_due(make_invoice, 46) == 312   # second period started


def test_cap_at_10_percent(make_invoice):
    assert days_after_due(make_invoice, 315) == 1040  # 10 periods = 15%, capped at 10%
    assert days_after_due(make_invoice, 400) == 1040


def test_fee_uses_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(300)])      # outstanding 10100
    # 1.5% of 10100 = 151.5 -> 152 (half up)
    assert late_fee(inv, inv.due + timedelta(days=16)) == 152


def test_no_fee_when_paid_in_full(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, inv.due + timedelta(days=60)) == 0


def test_no_due_date_raises(make_invoice):
    inv = make_invoice(due=None)
    with pytest.raises(InvoiceError) as e:
        late_fee(inv, date(2026, 6, 1))
    assert e.value.code == "late_fee.no_due_date"
