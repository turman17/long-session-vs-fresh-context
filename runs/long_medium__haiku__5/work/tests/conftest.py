from datetime import date

import pytest

from invoicer.models import Invoice, LineItem, Payment


@pytest.fixture
def make_invoice():
    def _make(lines=None, payments=None, due=date(2026, 3, 1), region="US-NY", discount_code=None):
        return Invoice(
            number="INV-2026-00001",
            customer="Acme Corp",
            issued=date(2026, 2, 1),
            due=due,
            lines=lines if lines is not None else [LineItem("SKU-1", "Widget", 2, 5000, 0)],
            payments=payments or [],
            discount_code=discount_code,
            region=region,
        )
    return _make


@pytest.fixture
def payment():
    return lambda cents, d=date(2026, 3, 5): Payment(cents, d)
