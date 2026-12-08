import pytest

from invoicer.errors import InvoiceError
from invoicer.money import format_cents, percent_of, split_evenly, to_cents


@pytest.mark.parametrize("text,cents", [("12.50", 1250), ("3", 300), ("-0.05", -5), ("1,200.00", 120000), ("0.1", 10)])
def test_to_cents(text, cents):
    assert to_cents(text) == cents


@pytest.mark.parametrize("text", ["", "abc", "1.234", "1.2.3", "$5"])
def test_to_cents_rejects(text):
    with pytest.raises(InvoiceError) as e:
        to_cents(text)
    assert e.value.code == "money.bad_amount"


def test_format_cents():
    assert format_cents(123456) == "$1,234.56"
    assert format_cents(-5) == "-$0.05"


def test_percent_of_rounds_half_up():
    assert percent_of(10100, 150) == 152   # 151.5 -> 152
    assert percent_of(10300, 150) == 155   # 154.5 -> 155
    assert percent_of(-10300, 150) == -155


def test_split_evenly():
    assert split_evenly(100, 3) == [34, 33, 33]
    assert sum(split_evenly(1001, 7)) == 1001
