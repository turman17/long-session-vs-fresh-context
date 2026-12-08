"""Invoice numbers: <PREFIX>-<YEAR>-<SEQ:05d>, e.g. INV-2026-00042."""

import re

from invoicer.errors import InvoiceError

PATTERN = re.compile(r"^(?P<prefix>[A-Z]{2,5})-(?P<year>\d{4})-(?P<seq>\d{5})$")


def format_number(prefix: str, year: int, seq: int) -> str:
    if not re.fullmatch(r"[A-Z]{2,5}", prefix):
        raise InvoiceError("numbering.bad_prefix", prefix)
    if not 1 <= seq <= 99_999:
        raise InvoiceError("numbering.bad_seq", str(seq))
    return f"{prefix}-{year}-{seq:05d}"


def parse_number(number: str) -> tuple[str, int, int]:
    m = PATTERN.match(number)
    if not m:
        raise InvoiceError("numbering.bad_number", number)
    return m["prefix"], int(m["year"]), int(m["seq"])


def next_number(last: str | None, prefix: str, year: int) -> str:
    if last is None:
        return format_number(prefix, year, 1)
    p, y, seq = parse_number(last)
    if p != prefix or y != year:
        return format_number(prefix, year, 1)
    return format_number(prefix, year, seq + 1)
