"""Date helpers for due dates and overdue checks."""

from datetime import date, timedelta

from invoicer.errors import InvoiceError

NET_TERMS = {"NET15": 15, "NET30": 30, "NET45": 45, "NET60": 60}


def due_date(issued: date, terms: str) -> date:
    try:
        return issued + timedelta(days=NET_TERMS[terms])
    except KeyError:
        raise InvoiceError("dates.unknown_terms", terms) from None


def days_overdue(due: date, today: date) -> int:
    """Whole days `today` is past `due`. 0 if not overdue yet."""
    return max((today - due).days, 0)


def is_weekend(d: date) -> bool:
    return d.weekday() >= 5


def next_business_day(d: date) -> date:
    while is_weekend(d):
        d += timedelta(days=1)
    return d
