from datetime import timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee


def test_no_fee_within_grace(make_invoice):
    inv = make_invoice(payments=[])
    assert late_fee(inv, inv.due + timedelta(days=15)) == 0


def test_first_started_period_charges_1_5_percent(make_invoice, payment):
    inv = make_invoice(payments=[payment(400)])   # outstanding 10000
    assert late_fee(inv, inv.due + timedelta(days=16)) == 150
    assert late_fee(inv, inv.due + timedelta(days=45)) == 150   # 30 days past grace


def test_each_started_period_adds_1_5_percent(make_invoice, payment):
    inv = make_invoice(payments=[payment(400)])
    assert late_fee(inv, inv.due + timedelta(days=46)) == 300   # 31 days past grace -> 2 periods
    assert late_fee(inv, inv.due + timedelta(days=15 + 180)) == 900


def test_capped_at_10_percent(make_invoice, payment):
    inv = make_invoice(payments=[payment(400)])
    assert late_fee(inv, inv.due + timedelta(days=15 + 181)) == 1000   # 7 periods would be 10.5%
    assert late_fee(inv, inv.due + timedelta(days=365)) == 1000


def test_based_on_outstanding_not_total(make_invoice, payment):
    inv = make_invoice(payments=[payment(4000)])   # outstanding 6400
    assert late_fee(inv, inv.due + timedelta(days=16)) == 96


def test_paid_invoice_has_no_fee(make_invoice, payment):
    inv = make_invoice(payments=[payment(10400)])
    assert late_fee(inv, inv.due + timedelta(days=400)) == 0


def test_no_due_date_raises(make_invoice):
    with pytest.raises(InvoiceError) as e:
        late_fee(make_invoice(due=None), make_invoice().issued)
    assert e.value.code == "late_fee.no_due_date"
