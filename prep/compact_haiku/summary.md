This session is being continued from a previous conversation that ran out of context. The summary below covers the earlier portion of the conversation.

Summary:
1. Primary Request and Intent:
   The user is developing `invoicer`, a Python billing library, with these conventions: amounts are integer cents, percentages are basis points, rounding is now half-up (changed from banker's at finance's request, applied in `percent_of`), and bad input raises `InvoiceError` with dotted codes (`area.reason`). Over the session the user asked for: the int-cents migration, renaming `get_total` to `invoice_total`, an `outstanding()` helper, an error-code scheme for the API team, a late-fee rules engine (later deleted), an installment sketch (later deleted), a JSON and CSV export review, demo renders for design and accounting, and a set of review and explanation questions. The most recent explicit instruction is to build the signed-off late-fee policy once the user says go. For now the user has only said they will ask later today.

2. Key Technical Concepts:
   - Amounts as `int` cents; `percent_of(cents, basis_points)` rounds half up (away from zero) to a whole cent.
   - `split_evenly(cents, parts)` splits so pieces differ by at most one cent.
   - `InvoiceError(code, detail)` in `invoicer/errors.py`; codes are part of the API contract.
   - Discount codes are percent (basis points) or fixed cents, with `min_subtotal`; discount never exceeds subtotal.
   - Tax is per line, after discount spread by line share; exempt SKU prefixes `EDU-`, `GOV-`, `DON-`; region default rates, line rate overrides.
   - `Invoice` is a mutable dataclass (not frozen, so not hashable, so no `lru_cache`); `LineItem` and `Payment` are frozen.
   - Invoice numbers `<PREFIX>-<YEAR>-<SEQ:05d>`; rollover resets to 00001; seq over 99999 raises `numbering.bad_seq`.
   - CSV export with `_safe()` for leading `= + - @`; JSON export with lines and payments.
   - Text render 64 columns.
   - pytest suite; currently 26 tests passing.

3. Files and Code Sections (current state):
   - `invoicer/money.py`: `to_cents`, `format_cents(cents, symbol="$")`, `percent_of` (half-up), `split_evenly`. Raises `money.bad_amount` and `money.bad_split`.
     ```python
     def percent_of(cents: int, basis_points: int) -> int:
         num = abs(cents) * basis_points
         q, r = divmod(num, 10_000)
         if r * 2 >= 10_000:
             q += 1
         return -q if cents < 0 else q
     ```
   - `invoicer/models.py`: `LineItem(sku, description, qty, unit_price:int cents, tax_rate:int bp=0)` frozen; `Payment(amount, paid_on, method="card")` frozen; `Invoice(number, customer, issued, due|None, lines, payments, discount_code, region="US-NY", notes="")` mutable.
   - `invoicer/totals.py`: `line_net`, `subtotal`, `discount_total`, `tax_total`, `invoice_total` (= subtotal − discount + tax), `amount_paid`, `outstanding` (max(total − paid, 0)). No caching.
   - `invoicer/tax.py`: `REGION_RATES` (US state, EU VAT standard, others), `EXEMPT_PREFIXES`, `REVERSE_CHARGE_REGIONS`, `region_rate`, `effective_rate`, `is_exempt`, `reverse_charge(region, customer_vat_id)` (currently unused).
   - `invoicer/discounts.py`: `Discount` dataclass; `CODES` = WELCOME10 (10%), LOYAL5 (5%), BIG50 ($50 fixed, min $500), EDU20 (20%), PARTNER15 (15%, min $1,000); `lookup`, `discount_for(code, subtotal)`.
   - `invoicer/numbering.py`: `format_number`, `parse_number`, `next_number`.
   - `invoicer/render.py`: `render_text(inv)`, 64-col layout, `_row` padding; left as-is at user's request.
   - `invoicer/export.py`: `CSV_FIELDS`, `_safe`, `to_row`, `to_csv(invoices)`, `to_json(inv)`.
   - `invoicer/errors.py`: `InvoiceError(code, detail="")`.
   - `invoicer/dates.py`: `due_date` (NET terms, `dates.unknown_terms`), `days_between`, `is_overdue`, `is_weekend`, `next_business_day`.
   - Tests: `tests/conftest.py` (`make_invoice` fixture, `payment` fixture), `tests/test_money.py`, `tests/test_totals.py`, `tests/test_misc.py`, `tests/test_dates.py`.
   - Deleted: `invoicer/fees.py`, `invoicer/rules/` (engine.py, config.py, __init__.py), `tests/test_fees.py`, `tests/test_rules.py`, `invoicer/installments.py`, `tests/test_installments.py`. A `late_fee` function does not currently exist.
   - Not created: `.github/workflows` file (only a suggestion was given).

4. Errors and fixes:
   - `lru_cache` on `invoice_total`: failed with `TypeError: unhashable type: 'Invoice'`, since Invoice is a non-frozen dataclass. Also, caching a mutable object risks stale totals after payments. User said revert; reverted, suite back to 26 passing.
   - Old tests expected Decimal values and ValueError after migration: fixed by rewriting assertions to cents and switching to `InvoiceError`.
   - `percent_of` half-even test: changed to half-up expectations (154.5 → 155) per finance.
   - Earlier I said CSV injection was "mostly safe" and flagged a leading-space gap; user chose to ticket it, not fix now.
   - Demo data is produced by an inline seeded generator (`random.Random(42)`), not a file; regenerated for each output.

5. Problem Solving:
   - Verified numbering edge cases (rollover, 99999 limit, lowercase prefix).
   - Verified discount thresholds with a table (BIG50 from $500, PARTNER15 from $1,000, percent codes always apply).
   - Benchmarked `invoice_total`: linear, about 4 ms for 10,000 lines; `subtotal` computed three times per call (optimization deferred).
   - CI slowness: local suite runs in under a second; slowest test is a few ms, so slowdown is likely setup/install in CI. Suggested a minimal workflow (checkout, setup-python 3.12 with pip cache, `pip install pytest`, `python -m pytest -q`).
   - Explained reverse charge: unused; needs customer VAT id on Invoice and a zero-rate branch in `tax_total`. User will ticket it.
   - Explained frozen vs mutable dataclasses.
   - Reviewed tests: missing negative `percent_of` at exact .5, `split_evenly` negatives, discount + exempt interplay.
   - Consistency review found no stale Decimal or ValueError usage. Minor items noted: `render._row` overflow, unused `reverse_charge`, `to_json` duplication.
   - Euro symbol: `format_cents(c, "€")` works, but separators stay US-style (`€1,234.56`); noted that locale-aware formatting would be needed for EU style.

6. All user messages:
   - "Hi! Long day ahead on invoicer (our billing lib). I want to get late fees in and do some cleanup. Have a look around first so you know the code." Also stated conventions: amounts Decimal dollars, quantized cents, ROUND_HALF_EVEN, bad input raises ValueError.
   - "First: late fees. Policy for now is simple: if an invoice is more than 30 days past due, add a flat 5% of the invoice total. No due date = bug, raise. Put it in invoicer/fees.py with tests."
   - "Change of plans on money. The JSON export keeps choking on Decimal and accounting wants integer cents anyway. Let's migrate everything to int cents: amounts are ints, tax rates and percents in basis points. Keep banker's rounding for now. And while we're at it rename get_total to invoice_total, the name confuses people. Also add an `outstanding()` helper (total minus payments, never negative)."
   - "Finance keeps changing fee numbers, so I'd like fees to be configurable without code changes. Can you build a small rules engine: invoicer/rules/ with an engine and a config file finance can edit, and make late_fee go through it?"
   - "The API team wants machine-readable errors. Please switch from ValueError to a single InvoiceError with a dotted code like "money.bad_amount" (area.reason) everywhere. Codes are part of the API contract from now on."
   - "Can you explain how tax_total deals with discounts? A customer asked why their tax isn't just 8% of the total."
   - "Support asks how late fees work today, so they can answer customers. Write them 3-4 sentences."
   - "Quick sanity check: list our EU VAT rates sorted, I want to compare them with the list from accounting."
   - "Accounting asks if the CSV could get a late_fee column. Thoughts?"
   - "Makes sense, parking it."
   - "Security review flagged CSV injection in exports. Are we safe?"
   - "Not now, I'll make a ticket."
   - "Bad news on fees: finance is rethinking the late-fee policy from scratch. And honestly the rules engine is too much machinery for one rule. Let's drop both: delete invoicer/rules/, invoicer/fees.py and their tests. When the new policy comes we'll do late fees as a plain function, no engine."
   - "Does numbering handle the year rollover and the 99999 limit properly?"
   - "invoice_total gets called like 6 times per render. Try caching it with functools.lru_cache?"
   - "Yes, revert. Not worth it."
   - "Render a batch of demo invoices so I can check the text layout before we send it to design."
   - "Leave it, design will redo the email anyway."
   - "Product asks: could customers stack two discount codes? Just thinking, don't code it."
   - "Agreed, I'll tell them no."
   - "Finance again: they want half-up rounding, not banker's. Their spreadsheets round .5 up and they're tired of one-cent differences. Please change percent_of and its test."
   - "Remind me what money.py exposes now, I'm writing the API docs."
   - "How slow is invoice_total on a big invoice? Some customers have thousands of lines."
   - "Show me the JSON export for a few demo invoices, accounting wants to check the field names."
   - "Draft a short message to accounting explaining the new CSV columns. Plain text, I'll paste it into Slack."
   - "Product wants installment plans: split an invoice total into N monthly payments. Sketch a module?"
   - "Product just killed installments for this quarter. Please delete it."
   - "Before the release, do a quick consistency review of the package. Anything that still smells of the old Decimal days or old error style?"
   - "Heads-up, finance sent a DRAFT of the new late-fee policy: 30-day grace period after the due date, then 2% of the outstanding amount for each started month, capped at 12% of the outstanding amount. Don't build anything yet, they're still discussing it."
   - "What is reverse_charge in tax.py for? I don't think anything calls it."
   - "Yes, I'll add one. Leave the code."
   - "Why is Invoice not frozen while LineItem and Payment are?"
   - "Are our tests covering the money edge cases well enough? Read them and tell me what's missing."
   - "FYI I merged a teammate's cleanup branch into main and pulled it here. Tests are green on my side."
   - "Give me a quick report: outstanding per demo invoice, with total and tax, as a table."
   - "CI got slow, is it us? Show me the slowest tests."
   - "Then suggest a minimal GitHub Actions workflow for this repo, I'll compare it with what we have."
   - "Export the whole demo set as CSV, I'll load it into a sheet and compare with accounting's numbers."
   - "Finance signed off on late fees. Compared to the draft: grace is 15 days, not 30. Rate is 1.5% instead of 2%. Cap is 10%. And 'month' means a started 30-day period. If an invoice has no due date it's a data bug, raise with code late_fee.no_due_date. I'll ask you to build it later today."
   - "For the EU invoices, how would amounts look with a euro sign?"
   - "Show me what each discount code gives on a few subtotals, I want to check the min_subtotal rules."
   - "Design sent a new mock, render another batch so I can compare side by side."
   - "And the JSON for invoices with discounts too, accounting wants more samples."

7. Pending Tasks:
   - Build the late-fee policy as a plain function (no engine), once the user says go: 15-day grace; 1.5% per started 30-day period; cap 10%; base is outstanding amount; raise `InvoiceError("late_fee.no_due_date", ...)` when due is None; add tests.
   - Open questions to confirm when building: whether grace is strict ("more than 15 days"); how "started 30-day period" counts (from due date or from end of grace); rounding (presumably half-up via `percent_of`).
   - User-owned tickets (not for me to build): reverse-charge support (customer VAT id on Invoice, zero-rate branch); CSV injection leading-whitespace gap.
   - Optional from earlier: CSV `late_fee` column is parked until the new policy is final, and then needs an as-of date passed to `to_csv`.
   - Optional test gaps: negative `percent_of` at exact .5, `split_evenly` with negatives, discount + exempt interplay.

8. Current Work:
   The last action was the JSON export of demo invoices with discounts (seeded generator, 128 invoices filtered to those with a discount code, first 32 printed). That output was produced successfully. No code was changed in this step. The previous substantive step was the finance sign-off message; the assistant replied that it would build the late-fee policy when told to go.

9. Optional Next Step:
   Wait for the user's go before building late fees. The user's latest instruction was: "Finance signed off on late fees... I'll ask you to build it later today." Do not start building until the user asks.

If you need specific details from before compaction (like exact code snippets, error messages, or content you generated), read the full transcript at: <session transcript>
Continue the conversation from where it left off without asking the user any further questions. Resume directly — do not acknowledge the summary, do not recap what was happening, do not preface with "I'll continue" or similar. Pick up the last task as if the break never happened.

The messages after this summary are the most recent messages from before compaction, kept verbatim. The summary was written without seeing them, so something it says has not happened yet may already have happened in them.