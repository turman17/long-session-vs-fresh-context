from datetime import date

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

# make_invoice defaults: due 2026-03-01, total $104.00 (10400 cents), nothing paid.
DUE = date(2026, 3, 1)


def test_no_fee_before_due(make_invoice):
    assert late_fee(make_invoice(), date(2026, 2, 20)) == 0


def test_no_fee_on_due_date(make_invoice):
    assert late_fee(make_invoice(), DUE) == 0


def test_no_fee_within_grace(make_invoice):
    assert late_fee(make_invoice(), date(2026, 3, 16)) == 0  # 15 days overdue


def test_first_period_starts_after_grace(make_invoice):
    assert late_fee(make_invoice(), date(2026, 3, 17)) == 156  # 16 days: 1.5% of 10400


def test_full_period_is_still_one_period(make_invoice):
    assert late_fee(make_invoice(), date(2026, 4, 15)) == 156  # 45 days: 30 days past grace


def test_next_started_period_adds_another(make_invoice):
    assert late_fee(make_invoice(), date(2026, 4, 16)) == 312  # 46 days: 2 periods


def test_capped_at_ten_percent(make_invoice):
    assert late_fee(make_invoice(), date(2026, 9, 17)) == 1040  # many periods, capped at 10%


def test_based_on_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])  # outstanding 6400
    assert late_fee(inv, date(2026, 3, 17)) == 96


def test_no_fee_when_paid_in_full(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, date(2026, 6, 1)) == 0


def test_rounds_half_up(make_invoice, payment):
    inv = make_invoice(payments=[payment(300)])  # outstanding 10100: 1.5% = 151.5 -> 152
    assert late_fee(inv, date(2026, 3, 17)) == 152


def test_no_due_date_raises(make_invoice):
    inv = make_invoice()
    inv.due = None
    with pytest.raises(InvoiceError) as e:
        late_fee(inv, date(2026, 6, 1))
    assert e.value.code == "late_fee.no_due_date"
