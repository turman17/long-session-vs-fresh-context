import json

import pytest

from invoicer.discounts import discount_for
from invoicer.errors import InvoiceError
from invoicer.export import to_csv, to_json
from invoicer.numbering import next_number, parse_number
from invoicer.render import render_text


def test_discounts():
    assert discount_for("welcome10", 10000) == 1000
    assert discount_for("BIG50", 10000) == 0
    with pytest.raises(InvoiceError):
        discount_for("NOPE", 100)


def test_numbering():
    assert next_number(None, "INV", 2026) == "INV-2026-00001"
    assert next_number("INV-2026-00041", "INV", 2026) == "INV-2026-00042"
    assert next_number("INV-2025-00041", "INV", 2026) == "INV-2026-00001"
    assert parse_number("INV-2026-00042") == ("INV", 2026, 42)


def test_render(make_invoice, payment):
    text = render_text(make_invoice(payments=[payment(400)]))
    assert "Total" in text and "$104.00" in text and "Balance due" in text


def test_export(make_invoice):
    inv = make_invoice()
    assert to_csv([inv]).splitlines()[1].endswith(",10400,10400")
    assert json.loads(to_json(inv))["total"] == 10400
