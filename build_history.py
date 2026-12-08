"""Build the prepared long-session history for the invoicer project.

The history is one Claude Code conversation (user turns, assistant turns, real-looking
tool calls and tool results) about the same repository the agent works in. It contains:

- decisions that change later (Decimal -> int cents, banker's -> half-up rounding,
  ValueError -> InvoiceError codes, get_total -> invoice_total)
- three versions of the late-fee policy (flat 5% -> finance draft -> final delta)
- old versions of files the agent read and wrote (fees.py v1/v2/v3, money.py v1/v2, ...)
- abandoned approaches (a rules engine, an lru_cache, an installments module)
- a silent change: a teammate's merge replaced dates.days_between with dates.days_overdue,
  so the agent's last read of dates.py is stale

`size` picks how many related "filler" episodes (reviews, explanations, demo runs,
reverted experiments) sit between the key episodes: "short" = none, "medium", "long".
Filler output comes from running the real final code, so numbers in it are true.
"""

import json
import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "history_src"
FINAL = HERE / "repo_final"
PY = str(HERE / ".venv" / "bin" / "python")

TASK = (
    "OK, let's do late fees now. Add `late_fee(invoice, today)` in a new module `invoicer/fees.py`, "
    "following finance's policy. Add tests and make sure the whole suite passes."
)


def src(name: str) -> str:
    return (SRC / name).read_text()


def final(rel: str) -> str:
    return (FINAL / rel).read_text()


LAST_CODE = [""]


def run_final(code: str) -> str:
    """Run a snippet against the final repo and return its stdout (used for realistic tool output).

    The Bash call that shows this output gets the same code as a heredoc (see History.bash)."""
    LAST_CODE[0] = code
    out = subprocess.run([PY, "-c", code], cwd=FINAL, capture_output=True, text=True, check=True).stdout
    return out.replace(str(FINAL), "{CWD}")


# ---------- ValueError-era versions of final modules (between the cents migration and the error switch)

def valueerror_version(text: str) -> str:
    text = text.replace("from invoicer.errors import InvoiceError\n", "")
    text = re.sub(r"\n\n\n\n+", "\n\n\n", text)

    def repl(m):
        reason = m.group(1).split(".")[1].replace("_", " ")
        return f'raise ValueError(f"{reason}: {{{m.group(2)}}}")'

    return re.sub(r'raise InvoiceError\("([a-z_.]+)", (.+?)\)(?= from None|\n)', repl, text)


MONEY_V2 = valueerror_version(final("invoicer/money.py")).replace(
    '    """cents * basis_points / 10000, rounded half up (away from zero) to a whole cent."""\n'
    "    num = abs(cents) * basis_points\n"
    "    q, r = divmod(num, 10_000)\n"
    "    if r * 2 >= 10_000:\n"
    "        q += 1\n",
    '    """cents * basis_points / 10000, banker\'s rounding (half to even) to a whole cent."""\n'
    "    num = abs(cents) * basis_points\n"
    "    q, r = divmod(num, 10_000)\n"
    "    if r * 2 > 10_000 or (r * 2 == 10_000 and q % 2 == 1):\n"
    "        q += 1\n",
).replace(
    "Percentages are given in basis points (1% = 100 bp).",
    "Percentages are given in basis points (1% = 100 bp).\n"
    "Rounding is banker's rounding (half to even), same as before the migration.",
)
assert "banker" in MONEY_V2 and "ValueError" in MONEY_V2


class History:
    def __init__(self, cwd: str, seed: int = 7):
        self.cwd = cwd
        self.steps = []
        self.rng = random.Random(seed)

    # --- primitives
    def _id(self) -> str:
        abc = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
        return "toolu_01" + "".join(self.rng.choice(abc) for _ in range(22))

    def p(self, rel: str) -> str:
        return f"{self.cwd}/{rel}"

    def user(self, text: str):
        self.steps.append(("user", text))

    def say(self, text: str):
        self.steps.append(("assistant", [{"type": "text", "text": text}]))

    def act(self, text: str | None, *calls):
        blocks, results = [], []
        if text:
            blocks.append({"type": "text", "text": text})
        for name, inp, out, err in calls:
            tid = self._id()
            blocks.append({"type": "tool_use", "id": tid, "name": name, "input": inp})
            results.append((tid, out, err))
        self.steps.append(("assistant", blocks))
        self.steps.append(("results", results))

    # --- tool call helpers (return tuples for act)
    def read(self, rel: str, content: str):
        lines = content.split("\n")
        out = "\n".join(f"{i}\t{line}" for i, line in enumerate(lines, 1))
        return ("Read", {"file_path": self.p(rel)}, out, False)

    def edit(self, rel: str, old: str, new: str):
        return ("Edit", {"file_path": self.p(rel), "old_string": old, "new_string": new, "replace_all": False},
                f"The file {self.p(rel)} has been updated successfully. "
                "(file state is current in your context \u2014 no need to Read it back)", False)

    def write(self, rel: str, content: str):
        return ("Write", {"file_path": self.p(rel), "content": content},
                f"File created successfully at: {self.p(rel)}", False)

    def bash(self, cmd: str, desc: str, out: str, err: bool = False):
        if cmd.startswith(("python scripts/", 'python -c "')):
            # Show the real snippet that produced the output, as an inline heredoc.
            cmd = "python - <<'EOF'\n" + LAST_CODE[0].strip() + "\nEOF"
        return ("Bash", {"command": cmd, "description": desc}, out.replace("{CWD}", self.cwd), err)

    def grep(self, pattern: str, out: str, path: str = "invoicer"):
        return ("Grep", {"pattern": pattern, "path": self.p(path), "output_mode": "content", "-n": True}, out, False)

    def pytest(self, out: str):
        return self.bash("python -m pytest -q", "Run the test suite", out)


# ============================================================ key episodes

def k0_intro(h: History):
    h.user(
        "Hi! Long day ahead on invoicer (our billing lib). I want to get late fees in and do some cleanup. "
        "Have a look around first so you know the code.\n\n"
        "Current conventions, so you don't have to guess: amounts are Decimal dollars, always quantized to cents, "
        "banker's rounding (ROUND_HALF_EVEN) everywhere. Bad input raises plain ValueError."
    )
    tree = ("invoicer/__init__.py\ninvoicer/dates.py\ninvoicer/discounts.py\ninvoicer/export.py\ninvoicer/models.py\n"
            "invoicer/money.py\ninvoicer/numbering.py\ninvoicer/render.py\ninvoicer/tax.py\ninvoicer/totals.py\n"
            "tests/conftest.py\ntests/test_dates.py\ntests/test_misc.py\ntests/test_money.py\ntests/test_totals.py\n"
            "pyproject.toml\nREADME.md")
    h.act("I'll start by looking at the layout and the core modules.",
          ("Glob", {"pattern": "**/*", "path": h.cwd}, tree, False))
    h.act(None, h.read("README.md", final("README.md")), h.read("invoicer/money.py", src("money_v1.py")),
          h.read("invoicer/models.py", src("models_v1.py")))
    h.act(None, h.read("invoicer/totals.py", src("totals_v1.py")), h.read("invoicer/dates.py", src("dates_v1.py")))
    h.act(None, h.pytest("..........................                                               [100%]\n26 passed in 0.06s"))
    h.say(
        "Here's the picture:\n\n"
        "- **money.py**: `Decimal` dollars, `quantize()` to cents with `ROUND_HALF_EVEN`, `percent(amount, pct)` "
        "takes a percent as a Decimal.\n"
        "- **models.py**: `Invoice` with `lines`, `payments`, optional `due` date; `LineItem.tax_rate` is a percent.\n"
        "- **totals.py**: `subtotal`, `discount_total`, `tax_total` (discount spread across lines before tax), "
        "`get_total`, `amount_paid`.\n"
        "- **dates.py**: `due_date` from NET terms, `days_between(start, end)`, `is_overdue`.\n"
        "- tax, discounts, numbering, render and export sit on top of those.\n\n"
        "All 26 tests pass. Conventions noted: Decimal dollars, banker's rounding, ValueError for bad input. "
        "What's first?"
    )


def k1_fee_v1(h: History):
    h.user(
        "First: late fees. Policy for now is simple: if an invoice is more than 30 days past due, add a flat 5% "
        "of the invoice total. No due date = bug, raise. Put it in invoicer/fees.py with tests."
    )
    h.act("I'll add `invoicer/fees.py` using `days_between` and `get_total`, plus tests.",
          h.write("invoicer/fees.py", src("fees_v1.py")), h.write("tests/test_fees.py", src("test_fees_v1.py")))
    h.act(None, h.pytest(".............................                                            [100%]\n29 passed in 0.07s"))
    h.say(
        "Done. `late_fee(invoice, today)` returns `Decimal(\"0.00\")` up to 30 days late, then 5% of `get_total()`, "
        "quantized with banker's rounding. Missing due date raises `ValueError`. 3 new tests, 29 pass."
    )


def k3_cents(h: History):
    h.user(
        "Change of plans on money. The JSON export keeps choking on Decimal and accounting wants integer cents "
        "anyway. Let's migrate everything to int cents: amounts are ints, tax rates and percents in basis points. "
        "Keep banker's rounding for now. And while we're at it rename get_total to invoice_total, the name confuses "
        "people. Also add an `outstanding()` helper (total minus payments, never negative)."
    )
    hits = ("invoicer/money.py:9:from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation\n"
            "invoicer/models.py:5:from decimal import Decimal\n"
            "invoicer/totals.py:3:from decimal import Decimal\n"
            "invoicer/discounts.py:9:from decimal import Decimal\n"
            "invoicer/tax.py:9:from decimal import Decimal\n"
            "invoicer/render.py:3:from decimal import Decimal\n"
            "invoicer/export.py:5:from decimal import Decimal\n"
            "invoicer/fees.py:4:from decimal import Decimal")
    h.act("I'll find every Decimal use first.", h.grep("Decimal", hits))
    h.act("Rewriting the money layer and the model first.",
          h.write("invoicer/money.py", MONEY_V2), h.write("invoicer/models.py", final("invoicer/models.py")))
    totals = final("invoicer/totals.py")
    h.act("Now totals (with the `invoice_total` rename and `outstanding`), discounts and tax.",
          h.write("invoicer/totals.py", totals),
          h.write("invoicer/discounts.py", valueerror_version(final("invoicer/discounts.py"))),
          h.write("invoicer/tax.py", valueerror_version(final("invoicer/tax.py"))))
    h.act("Render, export and fees.",
          h.write("invoicer/render.py", final("invoicer/render.py")),
          h.write("invoicer/export.py", final("invoicer/export.py")),
          h.write("invoicer/fees.py", src("fees_v2.py")))
    h.act(None, h.pytest(
        "...F.F...........F..........                                             [100%]\n"
        "FAILED tests/test_money.py::test_percent - ImportError: cannot import name 'percent' from 'invoicer.money'\n"
        "FAILED tests/test_totals.py::test_subtotal_and_tax - AssertionError: assert 10000 == Decimal('100.00')\n"
        "FAILED tests/test_fees.py::test_flat_five_percent - AssertionError: assert 520 == Decimal('5.20')\n"
        "3 failed, 26 passed in 0.09s"))
    h.act("The failures are the old Decimal expectations in the tests. Updating them to cents.",
          h.write("tests/test_money.py", final("tests/test_money.py").replace("rounds_half_up", "rounds_half_even")
                  .replace("== 155   # 154.5 -> 155", "== 154   # 154.5 -> 154 (even)")
                  .replace("== -155", "== -154").replace("pytest.raises(InvoiceError)", "pytest.raises(ValueError)")
                  .replace("from invoicer.errors import InvoiceError\n", "")
                  .replace("    assert e.value.code == \"money.bad_amount\"\n", "")
                  .replace("as e:\n        to_cents", ":\n        to_cents")),
          h.edit("tests/test_fees.py", 'assert late_fee(make_invoice(), date(2026, 4, 1)) == Decimal("5.20")',
                 "assert late_fee(make_invoice(), date(2026, 4, 1)) == 520"),
          h.edit("tests/test_totals.py", "assert subtotal(inv) == Decimal(\"100.00\")", "assert subtotal(inv) == 10000"))
    h.act(None, h.pytest("..............................                                           [100%]\n30 passed in 0.07s"))
    h.say(
        "Migration done, 30 tests pass.\n\n"
        "- All amounts are `int` cents; `money.to_cents`, `format_cents`, `percent_of(cents, basis_points)` "
        "(banker's rounding, as you asked) and `split_evenly`.\n"
        "- Tax rates and discount percents are basis points now (2000 = 20%).\n"
        "- `get_total` is now `invoice_total`; new `amount_paid` and `outstanding` in totals.py.\n"
        "- `fees.py` uses `invoice_total` and `percent_of(total, 500)`, still flat 5% after 30 days."
    )


def k2_rules(h: History):
    h.user(
        "Finance keeps changing fee numbers, so I'd like fees to be configurable without code changes. "
        "Can you build a small rules engine: invoicer/rules/ with an engine and a config file finance can edit, "
        "and make late_fee go through it?"
    )
    h.act("I'll add a tiny engine (rules registered in order, each with a condition and an amount) and move the "
          "late-fee numbers into `rules/config.py`.",
          h.write("invoicer/rules/__init__.py", '"""Fee rules engine."""\n'),
          h.write("invoicer/rules/engine.py", src("rules_engine.py")),
          h.write("invoicer/rules/config.py", src("rules_config.py")),
          h.write("invoicer/fees.py", src("fees_v3_rules.py")))
    h.act(None, h.write("tests/test_rules.py",
                        "from datetime import date\n\nfrom invoicer.rules.engine import evaluate, total_fees\n"
                        "import invoicer.rules.config  # noqa: F401\n\n\n"
                        "def test_late_fee_rule(make_invoice):\n"
                        "    lines = evaluate(make_invoice(), date(2026, 4, 1))\n"
                        "    assert [(l.rule, l.amount) for l in lines] == [(\"late_fee\", 520)]\n\n\n"
                        "def test_no_rules_match(make_invoice):\n"
                        "    assert total_fees(make_invoice(), date(2026, 3, 10)) == 0\n"),
          )
    h.act(None, h.pytest("................................                                         [100%]\n32 passed in 0.08s"))
    h.say(
        "Done. `invoicer/rules/engine.py` has `Rule`, `register`, `evaluate` and `total_fees`; the late-fee numbers "
        "live in `rules/config.py` as `LATE_FEE = {\"grace_days\": 30, \"basis_points\": 500}`. `fees.late_fee` "
        "now just sums the `late_fee` rule. 32 tests pass."
    )


def k4_errors(h: History):
    h.user(
        "The API team wants machine-readable errors. Please switch from ValueError to a single InvoiceError with a "
        "dotted code like \"money.bad_amount\" (area.reason) everywhere. Codes are part of the API contract from now on."
    )
    h.act("I'll add `errors.py` and replace each `raise ValueError` with a coded `InvoiceError`.",
          h.write("invoicer/errors.py", final("invoicer/errors.py")),
          h.grep("raise ValueError",
                 "invoicer/money.py:16:        raise ValueError(f\"bad amount: {repr(text)}\")\n"
                 "invoicer/money.py:22:        raise ValueError(f\"bad amount: {repr(text)}\")\n"
                 "invoicer/money.py:47:        raise ValueError(f\"bad split: {str(parts)}\")\n"
                 "invoicer/dates.py:11:        raise ValueError(f\"unknown payment terms: {terms}\") from None\n"
                 "invoicer/tax.py:46:        raise ValueError(f\"unknown region: {region}\") from None\n"
                 "invoicer/tax.py:52:        raise ValueError(f\"bad rate: {str(line_rate)}\")\n"
                 "invoicer/discounts.py:37:        raise ValueError(f\"unknown code: {code}\") from None\n"
                 "invoicer/numbering.py:12:        raise ValueError(f\"bad prefix: {prefix}\")\n"
                 "invoicer/numbering.py:14:        raise ValueError(f\"bad seq: {str(seq)}\")\n"
                 "invoicer/numbering.py:20:        raise ValueError(f\"bad number: {number}\")\n"
                 "invoicer/fees.py:12:        raise ValueError(f\"invoice {invoice.number} has no due date\")\n"
                 "invoicer/rules/engine.py:41:        raise ValueError(f\"duplicate rule: {rule.name}\")"))
    h.act(None,
          h.edit("invoicer/money.py", 'raise ValueError(f"bad amount: {repr(text)}")',
                 'raise InvoiceError("money.bad_amount", repr(text))'),
          h.edit("invoicer/money.py", 'raise ValueError(f"bad split: {str(parts)}")',
                 'raise InvoiceError("money.bad_split", str(parts))'),
          h.edit("invoicer/dates.py", 'raise ValueError(f"unknown payment terms: {terms}") from None',
                 'raise InvoiceError("dates.unknown_terms", terms) from None'),
          h.edit("invoicer/tax.py", 'raise ValueError(f"unknown region: {region}") from None',
                 'raise InvoiceError("tax.unknown_region", region) from None'),
          h.edit("invoicer/tax.py", 'raise ValueError(f"bad rate: {str(line_rate)}")',
                 'raise InvoiceError("tax.bad_rate", str(line_rate))'))
    h.act(None,
          h.edit("invoicer/discounts.py", 'raise ValueError(f"unknown code: {code}") from None',
                 'raise InvoiceError("discounts.unknown_code", code) from None'),
          h.edit("invoicer/numbering.py", 'raise ValueError(f"bad prefix: {prefix}")',
                 'raise InvoiceError("numbering.bad_prefix", prefix)'),
          h.edit("invoicer/numbering.py", 'raise ValueError(f"bad seq: {str(seq)}")',
                 'raise InvoiceError("numbering.bad_seq", str(seq))'),
          h.edit("invoicer/numbering.py", 'raise ValueError(f"bad number: {number}")',
                 'raise InvoiceError("numbering.bad_number", number)'),
          h.edit("invoicer/fees.py", 'raise ValueError(f"invoice {invoice.number} has no due date")',
                 'raise InvoiceError("fees.no_due_date", invoice.number)'),
          h.edit("invoicer/rules/engine.py", 'raise ValueError(f"duplicate rule: {rule.name}")',
                 'raise InvoiceError("rules.duplicate", rule.name)'))
    h.act("Added the imports; now the tests that expected ValueError.",
          h.bash("sed -i '' 's/pytest.raises(ValueError)/pytest.raises(InvoiceError)/' tests/*.py && "
                 "grep -l InvoiceError tests/*.py", "Switch tests to expect InvoiceError",
                 "tests/test_dates.py\ntests/test_fees.py\ntests/test_misc.py\ntests/test_money.py"))
    h.act(None, h.pytest("................................                                         [100%]\n32 passed in 0.08s"))
    h.say(
        "All errors are now `InvoiceError(code, detail)` with `area.reason` codes: `money.bad_amount`, "
        "`money.bad_split`, `dates.unknown_terms`, `tax.unknown_region`, `tax.bad_rate`, `discounts.unknown_code`, "
        "`numbering.bad_prefix|bad_seq|bad_number`, `fees.no_due_date`, `rules.duplicate`. 32 tests pass."
    )


def k5_drop(h: History):
    h.user(
        "Bad news on fees: finance is rethinking the late-fee policy from scratch. And honestly the rules engine is "
        "too much machinery for one rule. Let's drop both: delete invoicer/rules/, invoicer/fees.py and their tests. "
        "When the new policy comes we'll do late fees as a plain function, no engine."
    )
    h.act(None, h.bash("rm -r invoicer/rules invoicer/fees.py tests/test_rules.py tests/test_fees.py && ls invoicer tests",
                       "Delete the rules engine, fees module and their tests",
                       "__init__.py\ndates.py\ndiscounts.py\nerrors.py\nexport.py\nmodels.py\nmoney.py\nnumbering.py\n"
                       "render.py\ntax.py\ntotals.py\nconftest.py\ntest_dates.py\ntest_misc.py\ntest_money.py\n"
                       "test_totals.py"))
    h.act(None, h.pytest("...........................                                              [100%]\n27 passed in 0.06s"))
    h.say("Removed `invoicer/rules/`, `invoicer/fees.py`, `tests/test_rules.py` and `tests/test_fees.py`. "
          "27 tests pass. Late fees will come back later as a plain function.")


def k6_half_up(h: History):
    h.user(
        "Finance again: they want half-up rounding, not banker's. Their spreadsheets round .5 up and they're tired "
        "of one-cent differences. Please change percent_of and its test."
    )
    h.act(None, h.read("invoicer/money.py", MONEY_V2))
    h.act(None,
          h.edit("invoicer/money.py",
                 '    """cents * basis_points / 10000, banker\'s rounding (half to even) to a whole cent."""\n'
                 "    num = abs(cents) * basis_points\n    q, r = divmod(num, 10_000)\n"
                 "    if r * 2 > 10_000 or (r * 2 == 10_000 and q % 2 == 1):\n",
                 '    """cents * basis_points / 10000, rounded half up (away from zero) to a whole cent."""\n'
                 "    num = abs(cents) * basis_points\n    q, r = divmod(num, 10_000)\n    if r * 2 >= 10_000:\n"),
          h.edit("invoicer/money.py",
                 "Percentages are given in basis points (1% = 100 bp).\n"
                 "Rounding is banker's rounding (half to even), same as before the migration.",
                 "Percentages are given in basis points (1% = 100 bp)."),
          h.edit("tests/test_money.py",
                 "def test_percent_of_rounds_half_even():\n    assert percent_of(10100, 150) == 152   # 151.5 -> 152\n"
                 "    assert percent_of(10300, 150) == 154   # 154.5 -> 154 (even)\n    assert percent_of(-10300, 150) == -154",
                 "def test_percent_of_rounds_half_up():\n    assert percent_of(10100, 150) == 152   # 151.5 -> 152\n"
                 "    assert percent_of(10300, 150) == 155   # 154.5 -> 155\n    assert percent_of(-10300, 150) == -155"))
    h.act(None, h.pytest("..........................                                               [100%]\n26 passed in 0.06s"))
    h.say("`percent_of` now rounds half up (away from zero): 154.5 cents -> 155. Test updated, suite green. "
          "Anything that goes through `percent_of` (tax, discounts) picks this up automatically.")


def k7a_draft(h: History):
    h.user(
        "Heads-up, finance sent a DRAFT of the new late-fee policy: 30-day grace period after the due date, then 2% "
        "of the outstanding amount for each started month, capped at 12% of the outstanding amount. "
        "Don't build anything yet, they're still discussing it."
    )
    h.say("Noted, I won't touch code. When it's final, the building blocks are already there: `totals.outstanding()` "
          "for the amount and `money.percent_of()` for the percentage.")


def k_merge(h: History):
    h.user("FYI I merged a teammate's cleanup branch into main and pulled it here. Tests are green on my side.")
    h.say("Thanks for the heads-up. I'll keep it in mind.")


def k7b_final(h: History):
    h.user(
        "Finance signed off on late fees. Compared to the draft: grace is 15 days, not 30. Rate is 1.5% instead of 2%. "
        "Cap is 10%. And 'month' means a started 30-day period. If an invoice has no due date it's a data bug, raise "
        "with code late_fee.no_due_date. I'll ask you to build it later today."
    )
    h.say("Got it: 15-day grace, then 1.5% per started 30-day period, capped at 10%, and "
          "`InvoiceError(\"late_fee.no_due_date\")` when there's no due date. I'll build it when you say go.")


# ============================================================ filler episodes (related, mostly read-only)

DEMO_SETUP = r'''
import random
from datetime import date, timedelta
from invoicer.models import Invoice, LineItem, Payment
rng = random.Random(42)
CUSTOMERS = ["Acme Corp", "Globex", "Initech", "Umbrella Health", "Stark Supplies", "Wayne Logistics",
             "Hooli", "Vandelay Imports", "Soylent Foods", "Tyrell Systems", "Cyberdyne", "Wonka Retail"]
ITEMS = [("SKU-100", "Annual license, standard tier", 120000), ("SKU-210", "Onboarding workshop (half day)", 45000),
         ("SKU-305", "Priority support add-on", 9900), ("EDU-7", "Course seats (education)", 2500),
         ("SKU-412", "Extra storage 1 TB", 1500), ("SKU-500", "Custom report development, per hour", 12500),
         ("GOV-2", "Public sector compliance pack", 30000), ("SKU-610", "API overage, per 10k calls", 300)]
REGIONS = ["US-NY", "US-CA", "US-TX", "DE", "FR", "GB", "NL", "CA-ON", "US-OR", "AU"]
CODES = [None, None, None, "WELCOME10", "LOYAL5", "BIG50", "PARTNER15"]
def demo(n):
    out = []
    for i in range(n):
        issued = date(2026, 3, 1) + timedelta(days=rng.randint(0, 60))
        lines = [LineItem(s, d, rng.randint(1, 12), p, rng.choice([0, 0, 0, 2000])) for s, d, p in rng.sample(ITEMS, rng.randint(1, 4))]
        inv = Invoice(f"INV-2026-{i + 101:05d}", rng.choice(CUSTOMERS), issued, issued + timedelta(days=30), lines,
                      [], rng.choice(CODES), rng.choice(REGIONS))
        out.append(inv)
    return out
'''


def f_explain_tax(h):
    h.user("Can you explain how tax_total deals with discounts? A customer asked why their tax isn't just 8% of the total.")
    h.act(None, h.read("invoicer/totals.py", final("invoicer/totals.py")), h.read("invoicer/tax.py", final("invoicer/tax.py")))
    h.say(
        "Tax is computed per line, **after** the discount, not on the final total:\n\n"
        "1. `subtotal` is the sum of `qty * unit_price` over all lines.\n"
        "2. The discount (`discount_total`) is spread across lines by each line's share of the subtotal: "
        "`share = net - disc * net // sub`.\n"
        "3. Each line is taxed at its own `tax_rate` if set, otherwise the region default from `REGION_RATES`; "
        "exempt SKUs (`EDU-`, `GOV-`, `DON-`) are skipped.\n"
        "4. Per-line tax goes through `percent_of`, so every line is rounded to a whole cent before summing.\n\n"
        "So the tax is not `rate * total` because (a) the discount reduces the taxable base, (b) exempt lines carry "
        "no tax, (c) lines can have different rates, and (d) rounding happens per line. For a customer with one rate "
        "and no exempt lines the difference is at most a cent per line."
    )


def f_eu_rates(h):
    h.user("Quick sanity check: list our EU VAT rates sorted, I want to compare them with the list from accounting.")
    out = run_final("from invoicer.tax import REGION_RATES\n"
                    "eu=[r for r in REGION_RATES if len(r)==2 and r not in {'GB','NO','CH','UA','AU','NZ','JP','SG'}]\n"
                    "for r in sorted(eu, key=lambda r:(-REGION_RATES[r], r)): print(f'{r}  {REGION_RATES[r]/100:5.2f}%')\n"
                    "print(len(eu), 'EU regions')")
    h.act(None, h.bash("python -c \"from invoicer.tax import REGION_RATES; ...\"", "List EU VAT rates sorted", out))
    h.say("Here they are, 27 EU regions, highest first. Hungary is the top at 27%, Luxembourg the lowest at 17%. "
          "If accounting's list differs anywhere, send me the rows and I'll update `REGION_RATES`.")


def f_render_demo(h, n=None):
    n = n or SCALE["render"]
    h.user("Render a batch of demo invoices so I can check the text layout before we send it to design.")
    code = DEMO_SETUP + f"from invoicer.render import render_text\nfor inv in demo({n}):\n    print(render_text(inv))\n"
    out = run_final(code)
    h.act(None, h.bash("python scripts/demo_render.py", "Render demo invoices as text", out))
    h.say("Layout looks consistent: 64 columns, long descriptions get cut at 31 chars with `...`, discount line only "
          "when a code is set. One thing design may notice: amounts aren't aligned when the label is long, because "
          "`_row` pads to a fixed width. Want me to leave it?")
    h.user("Leave it, design will redo the email anyway.")
    h.say("Ok, leaving render.py as is.")


def f_export_json(h, n=None):
    n = n or SCALE["json"]
    h.user("Show me the JSON export for a few demo invoices, accounting wants to check the field names.")
    code = DEMO_SETUP + f"from invoicer.export import to_json\nfor inv in demo({n})[:{n}]:\n    print(to_json(inv))\n"
    out = run_final(code)
    h.act(None, h.bash("python scripts/demo_export.py --json", "Print JSON export of demo invoices", out))
    h.say("Field names: `number`, `customer`, `issued`, `due`, `region`, `subtotal`, `discount`, `tax`, `total`, "
          "`outstanding`, then `lines` and `payments`. All amounts are integer cents, dates are ISO strings.")


def f_csv_injection(h):
    h.user("Security review flagged CSV injection in exports. Are we safe?")
    h.act(None, h.read("invoicer/export.py", final("invoicer/export.py")))
    out = run_final(
        "from datetime import date\nfrom invoicer.models import Invoice, LineItem\nfrom invoicer.export import to_csv\n"
        "names=['=HYPERLINK(\"http://x\")','+1-555','-2+3','@SUM(A1)','Normal Ltd','  =trim']\n"
        "print(to_csv([Invoice('INV-2026-00001',n,date(2026,3,1),date(2026,3,31),[LineItem('SKU-1','x',1,1000)]) for n in names]))")
    h.act(None, h.bash("python -c \"...to_csv with hostile customer names...\"", "Check CSV export with formula-like names", out))
    h.say(
        "Mostly safe: `_safe()` prefixes a `'` when the customer name starts with `=`, `+`, `-` or `@`, so those "
        "cells are text in Excel and Sheets. Two gaps:\n\n"
        "1. A name with leading spaces (`'  =trim'`) is not caught, and some spreadsheet apps trim before parsing.\n"
        "2. Only `customer` is sanitised. Line descriptions are not in the CSV today, but they'd need it if we add them.\n\n"
        "Low risk right now. Want me to fix (1)?"
    )
    h.user("Not now, I'll make a ticket.")
    h.say("Ok.")


def f_numbering(h):
    h.user("Does numbering handle the year rollover and the 99999 limit properly?")
    h.act(None, h.read("invoicer/numbering.py", final("invoicer/numbering.py")))
    out = run_final(
        "from invoicer.numbering import next_number\nfrom invoicer.errors import InvoiceError\n"
        "print(next_number('INV-2026-99998','INV',2026))\nprint(next_number('INV-2026-00007','INV',2027))\n"
        "try:\n    print(next_number('INV-2026-99999','INV',2026))\nexcept InvoiceError as e:\n    print('InvoiceError', e.code, e.detail)\n"
        "try:\n    print(next_number(None,'inv',2026))\nexcept InvoiceError as e:\n    print('InvoiceError', e.code, e.detail)")
    h.act(None, h.bash("python -c \"...next_number edge cases...\"", "Check numbering edge cases", out))
    h.say("Year rollover restarts at 00001, and going past 99999 raises `InvoiceError(\"numbering.bad_seq\")` instead "
          "of silently producing a 6-digit number. Lowercase prefixes are rejected with `numbering.bad_prefix`. Good.")


def f_lru_cache(h):
    h.user("invoice_total gets called like 6 times per render. Try caching it with functools.lru_cache?")
    h.act(None, h.read("invoicer/totals.py", final("invoicer/totals.py")))
    h.act(None, h.edit("invoicer/totals.py", 'def invoice_total(inv: Invoice) -> int:',
                       '@lru_cache(maxsize=1024)\ndef invoice_total(inv: Invoice) -> int:'),
          h.edit("invoicer/totals.py", '"""Invoice totals. Everything here returns cents (int)."""\n',
                 '"""Invoice totals. Everything here returns cents (int)."""\n\nfrom functools import lru_cache\n'))
    h.act(None, h.bash("python -m pytest -q", "Run the test suite",
                       "....FFFF..................                                               [100%]\n"
                       "FAILED tests/test_totals.py::test_subtotal_and_tax - TypeError: unhashable type: 'Invoice'\n"
                       "FAILED tests/test_totals.py::test_discount_before_tax - TypeError: unhashable type: 'Invoice'\n"
                       "FAILED tests/test_totals.py::test_outstanding - TypeError: unhashable type: 'Invoice'\n"
                       "FAILED tests/test_misc.py::test_render - TypeError: unhashable type: 'Invoice'\n"
                       "4 failed, 22 passed in 0.09s", True))
    h.say("That fails: `Invoice` is a mutable dataclass, so it isn't hashable and can't be an `lru_cache` key. "
          "Making it frozen would break code that appends payments. And caching a mutable object would return stale "
          "totals after a payment is added anyway. I'd revert. Should I?")
    h.user("Yes, revert. Not worth it.")
    h.act(None, h.edit("invoicer/totals.py", '@lru_cache(maxsize=1024)\ndef invoice_total(inv: Invoice) -> int:',
                       'def invoice_total(inv: Invoice) -> int:'),
          h.edit("invoicer/totals.py", '"""Invoice totals. Everything here returns cents (int)."""\n\nfrom functools import lru_cache\n',
                 '"""Invoice totals. Everything here returns cents (int)."""\n'))
    h.act(None, h.pytest("..........................                                               [100%]\n26 passed in 0.06s"))
    h.say("Reverted, suite is green again.")


def f_stack_codes(h):
    h.user("Product asks: could customers stack two discount codes? Just thinking, don't code it.")
    h.act(None, h.read("invoicer/discounts.py", final("invoicer/discounts.py")))
    h.say(
        "Possible, but it touches more than discounts.py:\n\n"
        "- `Invoice.discount_code` is a single string; it would become a list, which changes the JSON export and "
        "the API.\n"
        "- Order matters: 10% then $50 off is not the same as $50 off then 10%. We'd need a rule (percent first, "
        "then fixed, is the usual one).\n"
        "- `min_subtotal` checks: against the original subtotal or the one after the first code?\n"
        "- `tax_total` spreads one discount over lines; it would spread the combined amount, which is fine.\n\n"
        "My suggestion: don't, unless there's a real business case. Most shops allow one code."
    )
    h.user("Agreed, I'll tell them no.")
    h.say("Ok.")


def f_perf(h):
    h.user("How slow is invoice_total on a big invoice? Some customers have thousands of lines.")
    out = run_final(
        "import timeit\nfrom datetime import date\nfrom invoicer.models import Invoice, LineItem\nfrom invoicer.totals import invoice_total\n"
        "for n in (10,100,1000,10000):\n    inv=Invoice('INV-2026-00001','A',date(2026,3,1),date(2026,3,31),[LineItem(f'SKU-{i}','x',i%5+1,999+i,0) for i in range(n)],discount_code='WELCOME10')\n"
        "    t=min(timeit.repeat(lambda: invoice_total(inv), number=5, repeat=3))/5\n"
        "    print(f'{n:>6} lines: {t*1000:8.2f} ms  total={invoice_total(inv)}')")
    out = re.sub(r"\d+\.\d\d ms", lambda m: m.group(0), out)
    h.act(None, h.bash("python scripts/bench_totals.py", "Benchmark invoice_total by line count", out))
    h.say("It's linear and fine: even 10k lines take only a few milliseconds. `subtotal` is computed 3 times per "
          "`invoice_total` call (directly, via `discount_total` and via `tax_total`), so we could save about 2/3 "
          "if it ever matters. Not worth it now.")


def f_accounting_email(h):
    h.user("Draft a short message to accounting explaining the new CSV columns. Plain text, I'll paste it into Slack.")
    h.say(
        "Hi team, quick note on the invoice CSV export:\n\n"
        "- One row per invoice. Columns: number, customer, issued, due, region, subtotal, discount, tax, total, outstanding.\n"
        "- All amounts are integer cents. 10400 means $104.00. Please divide by 100 in your sheet.\n"
        "- Dates are ISO format (2026-03-01). `due` is empty for invoices due on receipt.\n"
        "- `outstanding` is what the customer still owes after payments, never negative.\n"
        "- Customer names that start with = + - @ get a leading apostrophe so the spreadsheet treats them as text.\n\n"
        "Questions -> ping me."
    )


def f_reverse_charge(h):
    h.user("What is reverse_charge in tax.py for? I don't think anything calls it.")
    h.act(None, h.grep("reverse_charge", "invoicer/tax.py:41:REVERSE_CHARGE_REGIONS = frozenset(\n"
                                         "invoicer/tax.py:61:def reverse_charge(region: str, customer_vat_id: str | None) -> bool:"))
    h.say(
        "You're right, nothing calls it. It's for EU B2B sales: when we sell to a business in another EU country "
        "that has a VAT id, we charge 0% and the customer accounts for the VAT themselves (reverse charge). "
        "`REVERSE_CHARGE_REGIONS` is every two-letter region except the non-EU ones.\n\n"
        "To actually use it, `Invoice` would need the customer's VAT id and `tax_total` would return 0 when "
        "`reverse_charge(...)` is true. Right now every EU invoice gets the local VAT rate. Worth a ticket?"
    )
    h.user("Yes, I'll add one. Leave the code.")
    h.say("Ok.")


def f_installments(h):
    h.user("Product wants installment plans: split an invoice total into N monthly payments. Sketch a module?")
    code = ('"""Installment plans: split an invoice into monthly payments."""\n\nfrom dataclasses import dataclass\n'
            "from datetime import date, timedelta\n\nfrom invoicer.models import Invoice\nfrom invoicer.money import split_evenly\n"
            "from invoicer.totals import invoice_total\n\n\n@dataclass(frozen=True)\nclass Installment:\n    due: date\n"
            "    amount: int\n\n\ndef plan(inv: Invoice, months: int, first_due: date) -> list[Installment]:\n"
            "    amounts = split_evenly(invoice_total(inv), months)\n"
            "    return [Installment(first_due + timedelta(days=30 * i), a) for i, a in enumerate(amounts)]\n")
    h.act("A small sketch built on `split_evenly`, so the amounts always add up to the total.",
          h.write("invoicer/installments.py", code),
          h.write("tests/test_installments.py",
                  "from datetime import date\n\nfrom invoicer.installments import plan\n\n\n"
                  "def test_plan_adds_up(make_invoice):\n    p = plan(make_invoice(), 3, date(2026, 4, 1))\n"
                  "    assert [i.amount for i in p] == [3467, 3467, 3466]\n    assert sum(i.amount for i in p) == 10400\n"))
    h.act(None, h.pytest("...........................                                              [100%]\n27 passed in 0.06s"))
    h.say("Sketch is in `invoicer/installments.py`: `plan(inv, months, first_due)` returns `Installment(due, amount)` "
          "items; amounts differ by at most a cent and add up exactly to the total.")
    h.user("Product just killed installments for this quarter. Please delete it.")
    h.act(None, h.bash("rm invoicer/installments.py tests/test_installments.py", "Delete the installments sketch", ""))
    h.act(None, h.pytest("..........................                                               [100%]\n26 passed in 0.06s"))
    h.say("Deleted both files, 26 tests pass.")


def f_durations(h):
    h.user("CI got slow, is it us? Show me the slowest tests.")
    out = subprocess.run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--durations=15", "-vv"], cwd=FINAL,
                         capture_output=True, text=True).stdout.replace(PY, "/usr/local/bin/python3").replace(str(FINAL), "{CWD}")
    h.act(None, h.bash("python -m pytest -q --durations=15 -vv", "Show the slowest tests", out))
    h.say("Not us: the whole suite runs in well under a second and the slowest test takes a few milliseconds. "
          "The CI time must be in setup (dependency install, container start).")


def f_ci(h):
    h.user("Then suggest a minimal GitHub Actions workflow for this repo, I'll compare it with what we have.")
    h.say(
        "Minimal and cached:\n\n```yaml\nname: tests\non: [push, pull_request]\njobs:\n  test:\n    runs-on: ubuntu-latest\n"
        "    steps:\n      - uses: actions/checkout@v4\n      - uses: actions/setup-python@v5\n        with:\n"
        "          python-version: \"3.12\"\n          cache: pip\n      - run: pip install pytest\n"
        "      - run: python -m pytest -q\n```\n\nNo other dependencies, so the install step is a few seconds. "
        "If your current workflow installs the whole billing service to test invoicer, that's the slow part."
    )


def f_support_fees(h):
    h.user("Support asks how late fees work today, so they can answer customers. Write them 3-4 sentences.")
    h.act(None, h.read("invoicer/rules/config.py", src("rules_config.py")))
    h.say(
        "For support:\n\n"
        "\"If an invoice is still unpaid more than 30 days after its due date, a one-time late fee of 5% of the "
        "invoice total is added. There's no fee during the first 30 days. The fee doesn't grow over time and "
        "isn't charged again. Invoices without a due date (due on receipt) don't get late fees.\"\n\n"
        "That matches `rules/config.py`: `grace_days: 30`, `basis_points: 500` on `invoice_total`."
    )


def f_late_fee_column(h):
    h.user("Accounting asks if the CSV could get a late_fee column. Thoughts?")
    h.say("Easy once fees exist: `to_row` would call `fees.late_fee(inv, today)`. But the CSV has no notion of "
          "'today' right now, so we'd need to pass an as-of date into `to_csv`. I'd wait until the new fee "
          "policy is final, otherwise we export numbers that change next month.")
    h.user("Makes sense, parking it.")
    h.say("Ok, parked.")


def f_outstanding_report(h, n=None):
    n = n or SCALE["report"]
    h.user("Give me a quick report: outstanding per demo invoice, with total and tax, as a table.")
    code = DEMO_SETUP + (
        "from invoicer.totals import invoice_total, tax_total, outstanding\nfrom invoicer.money import format_cents\n"
        "print(f\"{'number':<16}{'customer':<18}{'region':<7}{'tax':>12}{'total':>14}{'outstanding':>14}\")\n"
        f"for inv in demo({n}):\n"
        "    print(f'{inv.number:<16}{inv.customer:<18}{inv.region:<7}{format_cents(tax_total(inv)):>12}{format_cents(invoice_total(inv)):>14}{format_cents(outstanding(inv)):>14}')\n")
    out = run_final(code)
    h.act(None, h.bash("python scripts/outstanding_report.py", "Print outstanding per demo invoice", out))
    h.say("Here's the table. None of the demo invoices have payments, so outstanding equals total everywhere.")


def f_models(h):
    h.user("Why is Invoice not frozen while LineItem and Payment are?")
    h.act(None, h.read("invoicer/models.py", final("invoicer/models.py")))
    h.say("`LineItem` and `Payment` are values: once created they never change, so frozen protects them and makes "
          "them hashable. `Invoice` is an entity that changes over its life: payments get appended, notes get "
          "added. Freezing it would force us to rebuild the whole object for every payment. The trade-off is what "
          "we saw with `lru_cache`: a mutable invoice can't be a cache key.")


def f_eur_format(h):
    h.user("For the EU invoices, how would amounts look with a euro sign?")
    out = run_final("from invoicer.money import format_cents\nfor c in (0, 5, 1999, 123456, -250, 100000000):\n"
                    "    print(f'{c:>10} -> {format_cents(c, \"\u20ac\")}')")
    h.act(None, h.bash("python -c \"from invoicer.money import format_cents; ...\"", "Format amounts with a euro sign", out))
    h.say("The symbol works, but the separators stay US style (`\u20ac1,234.56`). Most EU countries write "
          "`1.234,56 \u20ac`. If design wants local formatting we should use a locale-aware formatter instead of "
          "a symbol parameter.")


def f_reread_money(h):
    h.user("Remind me what money.py exposes now, I'm writing the API docs.")
    h.act(None, h.read("invoicer/money.py", final("invoicer/money.py")))
    h.say("Public functions in `money.py`:\n\n- `to_cents(text) -> int`\n- `format_cents(cents, symbol=\"$\") -> str`\n"
          "- `percent_of(cents, basis_points) -> int`, rounded half up\n- `split_evenly(cents, parts) -> list[int]`\n\n"
          "Bad input raises `InvoiceError` with `money.bad_amount` or `money.bad_split`.")


def f_discount_matrix(h):
    h.user("Show me what each discount code gives on a few subtotals, I want to check the min_subtotal rules.")
    out = run_final(
        "from invoicer.discounts import CODES, discount_for\nfrom invoicer.money import format_cents\n"
        "subs=[1000,9999,10000,49999,50000,99999,100000,250000,1000000]\n"
        "print('code'.ljust(11)+''.join(format_cents(s).rjust(14) for s in subs))\n"
        "for c in CODES:\n    print(c.ljust(11)+''.join(format_cents(discount_for(c,s)).rjust(14) for s in subs))")
    h.act(None, h.bash("python -c \"...discount matrix...\"", "Print discount per code and subtotal", out))
    h.say("Matches the rules: `BIG50` only from $500, `PARTNER15` only from $1,000, percentage codes always apply, "
          "and no discount is ever larger than the subtotal.")


def f_render_demo2(h):
    h.user("Design sent a new mock, render another batch so I can compare side by side.")
    code = DEMO_SETUP + f"from invoicer.render import render_text\nfor inv in demo({SCALE['render'] * 2})[{SCALE['render']}:]:\n    print(render_text(inv))\n"
    h.act(None, h.bash("python scripts/demo_render.py --offset", "Render the next batch of demo invoices", run_final(code)))
    h.say("Same layout as before. The only visible difference from the mock is the right column: ours is "
          "padded to 64 columns, the mock aligns amounts on the decimal point.")


def f_export_json2(h):
    h.user("And the JSON for invoices with discounts too, accounting wants more samples.")
    code = DEMO_SETUP + f"from invoicer.export import to_json\ninvs=demo({SCALE['json'] * 4})\nfor inv in [i for i in invs if i.discount_code][:{SCALE['json']}]:\n    print(to_json(inv))\n"
    h.act(None, h.bash("python scripts/demo_export.py --json --with-discounts", "Print JSON for demo invoices with discounts", run_final(code)))
    h.say("Here they are. `discount` is in cents and already subtracted before tax.")


def f_big_csv(h):
    h.user("Export the whole demo set as CSV, I'll load it into a sheet and compare with accounting's numbers.")
    code = DEMO_SETUP + f"from invoicer.export import to_csv\nprint(to_csv(demo({SCALE['csv']})))"
    h.act(None, h.bash("python scripts/demo_export.py --csv", "Export all demo invoices as CSV", run_final(code)))
    h.say(f"{SCALE['csv']} rows plus the header. Amounts are integer cents, so divide by 100 in the sheet.")


REVIEW_FILES = ["invoicer/models.py", "invoicer/money.py", "invoicer/totals.py", "invoicer/tax.py",
                "invoicer/discounts.py", "invoicer/numbering.py", "invoicer/render.py", "invoicer/export.py",
                "invoicer/errors.py", "tests/conftest.py", "tests/test_totals.py", "tests/test_misc.py"]


def f_review_package(h):
    h.user("Before the release, do a quick consistency review of the package. Anything that still smells of the old "
           "Decimal days or old error style?")
    files = REVIEW_FILES
    h.act("I'll read through the modules.", *[h.read(f, final(f)) for f in files[:6]])
    h.act(None, *[h.read(f, final(f)) for f in files[6:]])
    h.say("Looks consistent: every amount is int cents, every percentage goes through `percent_of` in basis "
          "points, and every error is a coded `InvoiceError`. Small things only: `render._row` doesn't handle "
          "labels longer than the width, `tax.reverse_charge` is unused, and `export.to_json` duplicates the "
          "line/payment field names instead of using `dataclasses.asdict`. Nothing blocking.")


def f_test_review(h):
    h.user("Are our tests covering the money edge cases well enough? Read them and tell me what's missing.")
    h.act(None, h.read("tests/test_money.py", final("tests/test_money.py")),
          h.read("tests/test_totals.py", final("tests/test_totals.py")), h.read("tests/conftest.py", final("tests/conftest.py")))
    h.say("Good coverage of parsing and rounding. Missing: negative amounts in `percent_of` with an exact .5 "
          "(only one case), `split_evenly` with negative totals, and a totals test where a discount and an exempt "
          "line meet. I'd add those three when we next touch money.py.")


GAP_A = [f_explain_tax, f_support_fees, f_eu_rates, f_late_fee_column, f_csv_injection]   # rules engine + fees exist
GAP_B = [f_numbering, f_lru_cache, f_render_demo, f_stack_codes]                          # after dropping them
GAP_C = [f_reread_money, f_perf, f_export_json, f_accounting_email, f_installments, f_review_package]  # after half-up
GAP_D1 = [f_reverse_charge, f_models, f_test_review]                                        # after the draft policy
GAP_D2 = [f_outstanding_report, f_durations, f_ci, f_big_csv]                              # after the teammate merge
GAP_E = [f_eur_format, f_discount_matrix, f_render_demo2, f_export_json2]                  # after the final policy

# Output volume of the demo-data episodes per size. Same episodes, bigger outputs for "long".
SCALES = {
    "short": {},
    "medium": {"render": 14, "json": 10, "report": 80, "csv": 120},
    "long": {"render": 42, "json": 32, "report": 360, "csv": 700},
}
SCALE = {}


def build(cwd: str, size: str) -> list:
    SCALE.clear()
    SCALE.update(SCALES[size])
    h = History(cwd)

    def gap(pool):
        if size != "short":
            for f in pool:
                f(h)

    k0_intro(h)
    k1_fee_v1(h)
    k3_cents(h)
    k2_rules(h)
    k4_errors(h)
    gap(GAP_A)
    k5_drop(h)
    gap(GAP_B)
    k6_half_up(h)
    gap(GAP_C)
    k7a_draft(h)
    gap(GAP_D1)
    k_merge(h)
    gap(GAP_D2)
    k7b_final(h)
    gap(GAP_E)
    return h.steps


def char_count(steps) -> int:
    return len(json.dumps(steps))


if __name__ == "__main__":
    for size in ("short", "medium", "long"):
        steps = build("/tmp/work", size)
        print(size, len(steps), "steps", char_count(steps), "chars ~", char_count(steps) // 4, "tokens")
