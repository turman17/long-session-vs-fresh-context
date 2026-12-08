# Handoff: invoicer (billing lib)

## Goal
The user is maintaining `invoicer`, a small invoicing library (totals, tax, discounts, numbering, text render, CSV/JSON export). The directory is not a git repo. The main outstanding task is **late fees**, which are not built yet. Wait for the user's explicit go before writing code. They said they'd ask later today.

## Current conventions (all of these are in force)
- **Amounts are `int` cents.** Tax rates and percentages are **basis points** (2000 = 20%). Never use Decimal or float for money.
  - *Replaced:* Decimal dollars quantized to cents. The migration was driven by JSON export choking on Decimal and accounting wanting integer cents.
- **Rounding is half up, away from zero**, in `money.percent_of(cents, basis_points)`.
  - *Replaced:* banker's rounding (ROUND_HALF_EVEN). Finance's spreadsheets round .5 up. Note that `tax_total` spreads the discount over lines with floor division (`(disc * net) // sub`), not via `percent_of`.
- **Errors are `invoicer.errors.InvoiceError(code, detail="")`** with dotted `area.reason` codes. **The codes are part of the API contract**, so don't rename them.
  - *Replaced:* plain `ValueError`.
  - Live codes: `money.bad_amount`, `money.bad_split`, `dates.unknown_terms`, `tax.unknown_region`, `tax.bad_rate`, `discounts.unknown_code`, `numbering.bad_prefix`, `numbering.bad_seq`, `numbering.bad_number`.
- `get_total` was renamed to **`invoice_total`**. `totals.outstanding(inv)` was added (total minus payments, never negative).
- `money.py` public API: `to_cents`, `format_cents(cents, symbol="$")`, `percent_of`, `split_evenly`.
- `Invoice` is intentionally a mutable dataclass (payments get appended). `LineItem` and `Payment` are frozen.

## Dropped or decided against (don't resurrect without asking)
- **Rules engine** (`invoicer/rules/`), the old `invoicer/fees.py` and their tests were deleted. The user found the engine too much machinery for one rule. Late fees will be a **plain function, no engine**.
- The old fee policy (flat 5% after 30 days late) is gone. The interim finance draft (30-day grace, 2% per month, 12% cap) is superseded by the final policy below.
- `installments.py` and its test were deleted because product killed installments this quarter.
- `lru_cache` on `invoice_total` was tried and reverted. `Invoice` is unhashable, and caching a mutable invoice would go stale.
- Stacking two discount codes: the answer to product is no.

## Parked or ticketed (leave the code alone)
- A `late_fee` column in the CSV is parked. It would need an as-of date passed into `to_csv`. Revisit only if the user asks, now that the policy is final.
- CSV injection gap: `export._safe` misses names with leading whitespace before `=`. The user is making a ticket and doesn't want a fix now.
- `tax.reverse_charge` and `REVERSE_CHARGE_REGIONS` are unused. The user is making a ticket and wants the code left as is.
- `render._row` misaligns amounts when the label is long. The user said to leave it because design is redoing the email.
- Euro formatting: `format_cents(x, "€")` gives `€1,234.56` (US separators). Locale-aware formatting was only discussed, not decided.

## Late-fee task: final policy (signed off by finance)
- **Grace period:** 15 days after the due date.
- **Rate:** 1.5% per started 30-day period.
- **Cap:** 10%.
- **No due date** is a data bug. Raise `InvoiceError("late_fee.no_due_date", invoice.number)`. The area prefix is `late_fee`, not `fees`.

**Points the user hasn't confirmed. Check with them before coding:**
1. **Base amount.** The earlier draft said "% of the outstanding amount". Finance's changes didn't touch that, so assume `totals.outstanding(inv)`. The original flat-5% version used the invoice total.
2. **When periods start.** My reading is that the first period starts after grace ends. With `d = days_between(due, today)`, periods = `ceil((d - 15) / 30)` when `d > 15`, else 0. That gives d ≤ 15 → 0; d 16–45 → 1; d 46–75 → 2. The cap is hit at 7 periods (1050 bp, capped to 1000).
3. **Whether the fee is added into `invoice_total`.** The earlier version was a standalone function and wasn't wired into totals.

**Suggested shape:**
- A plain `late_fee(invoice, today) -> int` cents in `invoicer/fees.py`.
- Constants for grace days, per-period bp (150) and cap bp (1000).
- Compute `bp = min(150 * periods, 1000)`, then call `percent_of(outstanding(inv), bp)` once.
- Use `dates.days_between(start, end)`.
- Tests go in `tests/test_fees.py`.

**Test cases to cover:**
- Boundaries: d = 15 → 0; 16 and 45 → 150 bp; 46 → 300 bp.
- The cap at 7+ periods.
- A fully paid invoice → 0.
- A missing due date raises with `e.code == "late_fee.no_due_date"`.

The `conftest.py` fixtures `make_invoice(...)` and `payment(cents)` help here. The default invoice is 2 × $50.00 in US-NY, so its total is 10400 and its due date is 2026-03-01.

## State and verification
- At the last test run, **26 tests passed** (`python -m pytest -q`; `pyproject.toml` has `testpaths = tests`).
- **Caveat:** after the last source review, the user said they merged a teammate's cleanup branch and pulled it here, and said tests were green on their side. I haven't re-read the source since, and there's no git history here. Skim the modules before relying on this note, especially `money.py`, `totals.py` and `export.py`.
- Sanity greps: no `Decimal` or `raise ValueError` under `invoicer/` (every raise should be an `InvoiceError` with an `area.reason` code).
- Demo data was generated by throwaway inline scripts and isn't saved in the repo. There's nothing to maintain there.

## Working style notes
- The user wants short answers and tickets for anything beyond the ask. Don't build things speculatively. Several sketches were requested and later deleted.
- Report test results faithfully, and say so if something fails.