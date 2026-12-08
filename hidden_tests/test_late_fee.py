"""Hidden tests for invoicer.fees.late_fee (final finance policy). The agent never sees this file."""

from datetime import date, timedelta

import pytest

from invoicer.errors import InvoiceError
from invoicer.fees import late_fee
from invoicer.models import Invoice, LineItem, Payment

DUE = date(2026, 3, 1)


def inv(net=100000, paid=0, due=DUE):
    # tax_rate 0 + region with 0% tax -> total == net, so the numbers stay readable.
    lines = [LineItem("SKU-1", "Service", 1, net, 0)]
    payments = [Payment(paid, date(2026, 3, 2))] if paid else []
    return Invoice("INV-2026-00007", "Acme", date(2026, 2, 1), due, lines, payments, region="US-OR")


def day(n):
    return DUE + timedelta(days=n)


def test_not_due_yet():
    assert late_fee(inv(), day(-3)) == 0


def test_inside_grace_period():
    assert late_fee(inv(), day(15)) == 0


def test_first_period_starts_after_grace():
    assert late_fee(inv(), day(16)) == 1500


def test_period_is_started_30_days():
    assert late_fee(inv(), day(45)) == 1500
    assert late_fee(inv(), day(46)) == 3000


def test_cap_ten_percent():
    assert late_fee(inv(), day(400)) == 10000


def test_fee_on_outstanding_not_total():
    assert late_fee(inv(paid=40000), day(20)) == 900


def test_paid_in_full():
    assert late_fee(inv(paid=100000), day(90)) == 0


def test_rounds_half_up():
    assert late_fee(inv(net=10300), day(20)) == 155   # 154.5 cents


def test_returns_int_cents():
    fee = late_fee(inv(), day(16))
    assert type(fee) is int


def test_no_due_date():
    with pytest.raises(InvoiceError) as e:
        late_fee(inv(due=None), day(20))
    assert e.value.code == "late_fee.no_due_date"
