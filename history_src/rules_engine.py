"""A tiny rules engine for fees.

A rule is a condition on an invoice plus an amount function. Rules are
registered in RULES and evaluated in order; every matching rule adds a fee
line. Rules are configured in invoicer/rules/config.py so finance can
change numbers without touching code.
"""

from dataclasses import dataclass
from datetime import date
from typing import Callable

from invoicer.models import Invoice


@dataclass(frozen=True)
class Context:
    invoice: Invoice
    today: date


@dataclass(frozen=True)
class Rule:
    name: str
    when: Callable[[Context], bool]
    amount: Callable[[Context], int]


@dataclass(frozen=True)
class FeeLine:
    rule: str
    amount: int


RULES: list[Rule] = []


def register(rule: Rule) -> Rule:
    if any(r.name == rule.name for r in RULES):
        raise ValueError(f"duplicate rule: {rule.name}")
    RULES.append(rule)
    return rule


def evaluate(invoice: Invoice, today: date) -> list[FeeLine]:
    ctx = Context(invoice, today)
    return [FeeLine(r.name, r.amount(ctx)) for r in RULES if r.when(ctx)]


def total_fees(invoice: Invoice, today: date) -> int:
    return sum(line.amount for line in evaluate(invoice, today))
