from datetime import date
from decimal import Decimal

import pytest

from invoicer.fees import late_fee


def test_no_fee_within_30_days(make_invoice):
    assert late_fee(make_invoice(), date(2026, 3, 31)) == Decimal("0.00")


def test_flat_five_percent(make_invoice):
    assert late_fee(make_invoice(), date(2026, 4, 1)) == Decimal("5.20")


def test_no_due_date(make_invoice):
    with pytest.raises(ValueError):
        late_fee(make_invoice(due=None), date(2026, 4, 1))
