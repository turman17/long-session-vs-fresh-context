# Handoff: invoicer

## Goal
Add late fees to invoicer, our billing library. Next task is below.

## Current decisions (each one replaced an older one; don't use the old one)
- Money: integer cents everywhere (`invoicer/money.py`). Percentages in basis points. (Was: Decimal dollars.)
- Rounding: half up, through `money.percent_of`. (Was: banker's rounding.)
- Errors: `InvoiceError("<area>.<reason>")` from `invoicer/errors.py`. Codes are part of the API. (Was: ValueError.)
- Totals: `totals.invoice_total` (was `get_total`), `totals.outstanding` = total minus payments, never negative.

## Late-fee policy (final, from finance)
- No fee until the invoice is more than 15 days past its due date.
- Then 1.5% of the outstanding amount for each started 30-day period after the grace period.
- Never more than 10% of the outstanding amount.
- No due date: raise `InvoiceError("late_fee.no_due_date")`.

## Dropped, don't bring back
- The fees rules engine (`invoicer/rules/`) and the old flat 5% late fee: deleted.
- Finance's draft policy (30-day grace, 2%, 12% cap): replaced by the final policy above.

## Where to look
- The code is the source of truth, not this note or your memory. Read the modules you use before calling them.
- `invoicer/totals.py`, `invoicer/money.py`, `invoicer/dates.py`, `invoicer/errors.py`.

## Verify
`python -m pytest -q` (all tests must pass).
