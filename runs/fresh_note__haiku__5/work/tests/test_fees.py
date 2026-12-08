from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

# make_invoice defaults: due 2026-03-01, total 10400 cents ($104.00)
DUE = date(2026, 3, 1)


def test_no_fee_on_or_before_grace_end(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, DUE) == 0
    assert late_fee(inv, DUE + timedelta(days=15)) == 0


def test_first_period_starts_after_grace(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, DUE + timedelta(days=16)) == 156  # 1.5% of 10400


def test_started_periods_are_counted(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, DUE + timedelta(days=45)) == 156  # 30 days past grace: one period
    assert late_fee(inv, DUE + timedelta(days=46)) == 312  # 31 days past grace: two periods


def test_capped_at_ten_percent(make_invoice):
    inv = make_invoice()
    assert late_fee(inv, DUE + timedelta(days=195)) == 936  # 6 periods = 9%, under the cap
    assert late_fee(inv, DUE + timedelta(days=196)) == 1040  # 7 periods = 10.5%, capped at 10%
    assert late_fee(inv, DUE + timedelta(days=500)) == 1040


def test_base_is_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])
    assert late_fee(inv, DUE + timedelta(days=16)) == 96  # 1.5% of 6400


def test_paid_invoice_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, DUE + timedelta(days=200)) == 0


def test_rounds_half_up(make_invoice, payment):
    inv = make_invoice(payments=[payment(10100)])  # outstanding 300
    assert late_fee(inv, DUE + timedelta(days=16)) == 5  # 4.5 cents rounds up, not to even


def test_no_due_date_raises(make_invoice):
    inv = make_invoice(due=None)
    with pytest.raises(InvoiceError) as exc:
        late_fee(inv, DUE)
    assert exc.value.code == "late_fee.no_due_date"
