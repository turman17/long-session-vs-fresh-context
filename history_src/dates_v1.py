"""Date helpers for due dates and overdue checks."""

from datetime import date, timedelta

NET_TERMS = {"NET15": 15, "NET30": 30, "NET45": 45, "NET60": 60}


def due_date(issued: date, terms: str) -> date:
    try:
        return issued + timedelta(days=NET_TERMS[terms])
    except KeyError:
        raise ValueError(f"unknown payment terms: {terms}") from None


def days_between(start: date, end: date) -> int:
    """Signed number of days from start to end."""
    return (end - start).days


def is_overdue(invoice, today: date) -> bool:
    return invoice.due is not None and today > invoice.due


def is_weekend(d: date) -> bool:
    return d.weekday() >= 5


def next_business_day(d: date) -> date:
    while is_weekend(d):
        d += timedelta(days=1)
    return d
