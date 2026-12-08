from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee

DUE = date(2026, 3, 1)   # make_invoice default due date; outstanding 104.00


def late_by(days):
    return DUE + timedelta(days=days)


def test_not_yet_due(make_invoice):
    assert late_fee(make_invoice(), late_by(-5)) == 0


def test_no_fee_within_grace(make_invoice):
    assert late_fee(make_invoice(), late_by(15)) == 0


def test_first_period_starts_after_grace(make_invoice):
    assert late_fee(make_invoice(), late_by(16)) == 156    # 1.5% of 104.00


def test_started_period_counts_in_full(make_invoice):
    assert late_fee(make_invoice(), late_by(45)) == 156    # still period one
    assert late_fee(make_invoice(), late_by(46)) == 312    # period two started


def test_capped_at_ten_percent(make_invoice):
    assert late_fee(make_invoice(), late_by(196)) == 1040  # 7 periods = 10.5%, capped
    assert late_fee(make_invoice(), late_by(400)) == 1040


def test_based_on_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])            # outstanding 64.00
    assert late_fee(inv, late_by(46)) == 192                # 2 x 1.5%


def test_paid_in_full_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, late_by(400)) == 0


def test_rounds_half_up(make_invoice, payment):
    inv = make_invoice(payments=[payment(300)])             # outstanding 101.00
    assert late_fee(inv, late_by(16)) == 152                # 151.5 cents -> 152


def test_no_due_date(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), late_by(400))
    assert e.value.code == "late_fee.no_due_date"
