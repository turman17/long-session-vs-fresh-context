This session is being continued from a previous conversation that ran out of context. The summary below covers the earlier portion of the conversation.

Summary:
1. Primary Request and Intent:
   The user is working on `invoicer`, their billing library, through a long day of feature work and cleanup. The latest explicit item is the finalized late-fee policy, which I must build only when the user says so ("I'll ask you to build it later today"). The last completed request was JSON export samples for demo invoices with discounts, for accounting. The conventions have changed during the session:
   - Amounts are int cents.
   - Tax rates and percents are in basis points.
   - Rounding is now half-up (away from zero) in `percent_of`. Finance asked for this to replace banker's rounding.
   - Errors are `InvoiceError(code, detail)` with dotted `area.reason` codes. Codes are an API contract.
   - `get_total` was renamed to `invoice_total`.

2. Key Technical Concepts:
   - Int cents everywhere. Never Decimal or float.
   - Basis points: 1% = 100 bp, 2000 = 20%.
   - `percent_of(cents, bp)` uses integer `divmod` and rounds half up (away from zero), with sign handling for negatives.
   - `InvoiceError(code, detail="")` is a single exception class with `.code` and `.detail`.
   - `Invoice` is a mutable dataclass. `LineItem` and `Payment` are frozen. This is why `lru_cache` on `invoice_total` is not viable.
   - Tax is computed per line after the discount is spread across lines by their share of the subtotal (`share = net - disc*net//sub`). The line's own `tax_rate` wins over the region default, and `EDU-`, `GOV-` and `DON-` SKUs are exempt.
   - Discounts are either a percentage or a fixed amount, with a `min_subtotal` rule, and are capped at the subtotal.
   - Numbering format is `PREFIX-YEAR-SEQ05`. Rollover resets to 1, and exceeding 99999 raises `numbering.bad_seq`.
   - The CSV formula-injection guard `_safe` only prefixes `'` when the first character is `= + - @`. It misses leading whitespace, and the user said they will make a ticket.
   - `tax.reverse_charge` and `REVERSE_CHARGE_REGIONS` exist but nothing calls them. A ticket is planned and the code stays.
   - `invoice_total` is linear, about 4 ms for 10k lines. `subtotal` is recomputed 3 times per call, which is not worth optimizing now.

3. Files and Code Sections:
   - `invoicer/money.py`
     - Public API: `to_cents(text)`, `format_cents(cents, symbol="$")`, `percent_of(cents, basis_points)`, `split_evenly(cents, parts)`. Errors are `money.bad_amount` and `money.bad_split`.
     - The latest edit made `percent_of` round half up:
     ```python
     def percent_of(cents: int, basis_points: int) -> int:
         """cents * basis_points / 10000, rounded half up (away from zero) to a whole cent."""
         num = abs(cents) * basis_points
         q, r = divmod(num, 10_000)
         if r * 2 >= 10_000:
             q += 1
         return -q if cents < 0 else q
     ```
     - The module docstring no longer mentions banker's rounding.
   - `invoicer/errors.py`
     - `InvoiceError(Exception)` with `__init__(self, code, detail="")`, which sets `.code` and `.detail`. The message is `f"{code}: {detail}"`.
   - `invoicer/models.py`
     - Frozen `LineItem(sku, description, qty, unit_price, tax_rate=0)`, frozen `Payment(amount, paid_on, method="card")`, and mutable `Invoice(number, customer, issued, due | None, lines, payments, discount_code, region="US-NY", notes="")`.
   - `invoicer/totals.py`
     - `line_net`, `subtotal`, `discount_total`, `tax_total`, `invoice_total`, `amount_paid`, and `outstanding` (`max(total - paid, 0)`). The `lru_cache` attempt was reverted.
   - `invoicer/tax.py`
     - `REGION_RATES` in bp, `EXEMPT_PREFIXES`, `REVERSE_CHARGE_REGIONS`, `region_rate` (`tax.unknown_region`), `effective_rate` (`tax.bad_rate`), `is_exempt`, and the unused `reverse_charge`.
   - `invoicer/discounts.py`
     - The `Discount` dataclass has `basis_points`, `fixed` and `min_subtotal`. Codes are WELCOME10 (10%), LOYAL5 (5%), BIG50 ($50 fixed, min $500), EDU20 (20%) and PARTNER15 (15%, min $1,000). `lookup` raises `discounts.unknown_code`.
   - `invoicer/numbering.py`
     - `format_number`, `parse_number` and `next_number`. Codes are `numbering.bad_prefix`, `numbering.bad_seq` and `numbering.bad_number`.
   - `invoicer/dates.py`
     - `due_date(issued, terms)` raises `dates.unknown_terms`. `days_between(start, end)` is signed. `is_overdue`, `is_weekend` and `next_business_day` also live here.
   - `invoicer/render.py`
     - `render_text` produces a 64-column plain-text layout, truncating descriptions at 31 characters plus `...`. The user said to leave the alignment as is.
   - `invoicer/export.py`
     - `CSV_FIELDS = [number, customer, issued, due, region, subtotal, discount, tax, total, outstanding]`. `to_row`, `to_csv` and `to_json` are here. The JSON adds `lines` and `payments`, and amounts are int cents.
   - Tests: `tests/conftest.py` (`make_invoice` and `payment` fixtures), `test_money.py`, `test_totals.py`, `test_misc.py` and `test_dates.py`. The suite is currently 26 tests, all passing.
   - Deleted by user request: `invoicer/rules/`, `invoicer/fees.py`, `tests/test_rules.py`, `tests/test_fees.py`, `invoicer/installments.py` and `tests/test_installments.py`.

4. Errors and fixes:
   - After the int-cents migration, three tests failed on old Decimal expectations (`test_percent` import, `subtotal == Decimal`, and the late-fee 5.20 expectation). I updated them to cents and `percent_of_*`.
   - `lru_cache` on `invoice_total` raised `TypeError: unhashable type: 'Invoice'`, which broke 4 tests. I explained that freezing would break payment appends and caching would go stale. The user said "Yes, revert. Not worth it." I reverted it and the suite is green again.
   - In `render.py`, the `Discount` line can show `-$0.00` when a min_subtotal is not met. I noticed it in the demo output and did not act on it.

5. Problem Solving:
   - The int-cents migration was completed across all modules.
   - The error-code system was added and applied to every raise.
   - The deliberate design checks (caching, stacking codes, installments, reverse charge) all ended in no code change or a revert.
   - Nothing is currently being debugged.

6. All user messages:
   - "Hi! Long day ahead on invoicer (our billing lib). I want to get late fees in and do some cleanup. Have a look around first so you know the code. Current conventions, so you don't have to guess: amounts are Decimal dollars, always quantized to cents, banker's rounding (ROUND_HALF_EVEN) everywhere. Bad input raises plain ValueError."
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
   - Build late fees as a plain function when the user asks, with no rules engine. The user has said they will request it later today.
   - The final policy is: no fee through a 15-day grace period after the due date. After that, 1.5% per started 30-day period, capped at 10%. A missing due date raises `InvoiceError("late_fee.no_due_date")`.
   - The finance draft said the base is the "outstanding amount", and `totals.outstanding()` exists for that. The sign-off message did not restate the base, so confirm it before building.
   - Nothing else is queued in the code. The user will handle the tickets themselves: leading-whitespace CSV injection, wiring up `reverse_charge`, and the CSV `late_fee` column (parked until the policy is final). The test gaps I suggested adding to money.py tests (negative exact-.5 cases, `split_evenly` with negatives, and a discount plus exempt-line total) are not requested yet.

8. Current Work:
   The last action was printing JSON exports (`to_json`) for the first 32 discounted demo invoices (seed 42, 128 generated). This was for accounting to review field names and discount samples, and the user has not replied. The fields are `number, customer, issued, due, region, subtotal, discount, tax, total, outstanding, lines[], payments[]`. The amounts are int cents. No code was changed in that step. The repo is clean and 26 tests pass.

9. Optional Next Step:
   No coding step should be started now. The user said "I'll ask you to build it later today" about the late-fee function, so wait for their go-ahead. When it comes, implement the plain-function late fee with the final policy and add tests. First confirm with the user whether the fee base is `invoice_total` or `outstanding()`, because the draft said "outstanding amount" and the sign-off message did not restate it.

If you need specific details from before compaction (like exact code snippets, error messages, or content you generated), read the full transcript at: <session transcript>
Continue the conversation from where it left off without asking the user any further questions. Resume directly — do not acknowledge the summary, do not recap what was happening, do not preface with "I'll continue" or similar. Pick up the last task as if the break never happened.

The messages after this summary are the most recent messages from before compaction, kept verbatim. The summary was written without seeing them, so something it says has not happened yet may already have happened in them.