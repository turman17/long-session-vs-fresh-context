from datetime import date

import pytest

from invoicer.dates import days_overdue, due_date, next_business_day
from invoicer.errors import InvoiceError


def test_due_date():
    assert due_date(date(2026, 1, 31), "NET30") == date(2026, 3, 2)


def test_unknown_terms():
    with pytest.raises(InvoiceError):
        due_date(date(2026, 1, 1), "NET7")


def test_days_overdue():
    assert days_overdue(date(2026, 3, 1), date(2026, 3, 11)) == 10
    assert days_overdue(date(2026, 3, 1), date(2026, 2, 20)) == 0


def test_next_business_day():
    assert next_business_day(date(2026, 3, 7)) == date(2026, 3, 9)
