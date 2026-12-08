# One long session or a fresh agent?

Does a long Claude Code session full of **related, conflicting** history (decisions that changed,
old versions of files, abandoned approaches) hurt a coding task, compared with a fresh agent that
gets a short handoff note? Follow-up to the "12-line conventions file" experiment, where 62k tokens
of *unrelated* noise didn't hurt.

## The task

`repo_final/` is a small Python billing library (`invoicer`). The task, identical in every condition:

> OK, let's do late fees now. Add `late_fee(invoice, today)` in a new module `invoicer/fees.py`,
> following finance's policy. Add tests and make sure the whole suite passes.

10 hidden pytest tests (`hidden_tests/test_late_fee.py`, never shown to the agent) check the final
policy: 15-day grace, 1.5% of the outstanding amount per started 30-day period, 10% cap, half-up
rounding via `money.percent_of`, int cents, `InvoiceError("late_fee.no_due_date")`.
`reference/fees.py` passes 10/10.

## The history (build_history.py, transcript.py)

The long-session conditions resume a **prepared Claude Code session**: `transcript.py` writes a
session file in Claude Code's own JSONL format (user turns, assistant turns, `tool_use` /
`tool_result` blocks) into `~/.claude/projects/<encoded work dir>/`, and the trial runs
`claude -p --resume <id>`. To the model it is its own earlier conversation. The session file is
deleted after each trial.

What the history contains, in order:

1. Conventions: Decimal dollars, banker's rounding, `ValueError`. The agent reads `money.py`,
   `models.py`, `totals.py`, `dates.py` (old versions, `dates.days_between`).
2. Late fee v1: flat 5% of the total after 30 days (agent writes `fees.py` v1).
3. Migration to int cents + rename `get_total` -> `invoice_total` + `outstanding()` (fees.py v2).
4. A rules engine for fees (`invoicer/rules/`), late fee moved into it (fees.py v3).
5. `ValueError` -> `InvoiceError("area.reason")` (fees used `fees.no_due_date`).
6. Rules engine and fees deleted ("finance is rethinking the policy").
7. Rounding changed to half up.
8. Finance's **draft** policy: 30-day grace, 2% per started month, 12% cap. "Don't build yet."
9. "I merged a teammate's cleanup branch" (no details). **Silent change**: on disk,
   `dates.days_between` no longer exists, `dates.days_overdue(due, today)` does. The history never
   shows the new file.
10. Final policy as a **delta** to the draft: "grace 15 not 30, 1.5% instead of 2%, cap 10%,
    'month' = started 30-day period, raise `late_fee.no_due_date`".

`short` has only these key episodes. `medium` and `long` add related filler between them:
explanations, reviews, demo renders/exports (real output of the real code), reverted experiments
(an `lru_cache`, an installments module), test runs. Measured history size on top of Claude Code's
own system prompt: about 29k / 85k / 149k tokens (`measure.py`; see `first_call_context` in results).

## Conditions

| Condition | What the agent gets |
|---|---|
| `fresh_bare` | the repo + the task only (control) |
| `fresh_note` | the repo + `handoff/handwritten.md` + the task |
| `fresh_agentnote` | the repo + a note written by the agent at the end of the long session (`prep/agentnote_<model>/note.md`) + the task |
| `long_short` / `long_medium` / `long_long` | resumed session with the history above, then the task |
| `compact_long` | the long history, compacted once with a real `/compact` in print mode (`prep/compact_<model>/summary.md`), then the task |

## Rerun

```bash
python3 -m venv .venv && .venv/bin/pip install pytest
export TRIAL_TMP=/some/tmp/dir            # trial work dirs go here
.venv/bin/python run.py --prep-compact --prep-agent-note --model sonnet
.venv/bin/python run.py --cond fresh_note --cond long_long --model sonnet --n 5
.venv/bin/python make_results.py          # RESULTS.md + results.json
```

Each trial: `claude -p "<prompt>" --model <m> --output-format stream-json --verbose
--tools Bash,Read,Edit,Write,Glob,Grep --permission-mode bypassPermissions --safe-mode
--strict-mcp-config --mcp-config '{"mcpServers":{}}' --max-budget-usd 4` in a fresh temp copy of
`repo_final/`, with `.venv/bin` first on `PATH` so `python -m pytest` works. Concurrency 2.

Saved per trial in `runs/<cond>__<model>__<i>/`: `result.json` (cost, tokens, time, process
signals, score), `events.jsonl` (the full stream, email and local paths redacted) and `work/` (the
repo as the agent left it). `score.py` runs the hidden tests on a copy of `work/`, probes
`late_fee` at 16/46/400 days to classify which policy was implemented (final / draft / old 5%),
and checks the code for superseded decisions (Decimal, ROUND_HALF_EVEN, ValueError, `get_total`,
`days_between`, `invoicer.rules`).

## What could still leak in

`--safe-mode` turns off CLAUDE.md, skills, plugins, hooks and MCP servers, but admin-managed
settings still apply, and Claude Code still adds its own session context (date, environment,
account) to the prompt. Raw stream files are redacted for the account email and local paths.
Claude Code version: 2.1.302. Models resolve to whatever `sonnet` / `haiku` mean on the run date
(see `resolved_models` in each result).

## Files

- `repo_final/` the repo as it is on disk at the end of the history
- `history_src/` old file versions used in the history
- `build_history.py`, `transcript.py` build and write the prepared session
- `run.py` runs trials, `score.py` scores them, `make_results.py` builds `RESULTS.md`
- `measure.py` measures history size in tokens (`prep/history_sizes.json`)
- `charts.py` draws the article charts from `results.json`
- `handoff/handwritten.md` the handoff note used in `fresh_note`
- `prep/` compaction summary, agent-written note, their costs; `extra_costs.json` lists pilot,
  measurement and discarded runs (the first prep runs used a history with two realism bugs, see below)

## Known issues

- The first version of the history leaked my local repo path in a pytest output and ran
  `python scripts/...` files that didn't exist. The agent spotted both when writing its handoff note.
  I fixed the history (outputs now show the real snippet as a heredoc), discarded those runs and redid
  the prep. Their cost is in `prep/extra_costs.json`.
- `events.jsonl` redaction bug: the first email regex also matched `\n@pytest.mark...` inside code
  and broke some JSON lines. Scores and process signals were computed before redaction, so only the
  archive was affected. `repair_events.py` restored the decorator text from context (parametrize vs
  fixture is a best guess). Afterwards local paths and the username were scrubbed from `runs/` and `prep/`.
- `compact_long` cost: a resumed compacted session restores the session's cost counter, so the CLI's
  `total_cost_usd` includes the one-time `/compact` run. `make_results.py` subtracts the prep cost
  (`cost_reported_usd` keeps the raw value).
- `prep/*/meta.json` paths were scrubbed, so to rerun `compact_long`, delete `prep/compact_<model>/`
  and run `--prep-compact` again.
- Haiku cost at 149k is ~5x the 85k cost for ~1.6x the tokens (see `modelUsage` in the events).
  Possibly a long-context price tier; not verified.
- After `/compact`, Claude Code attached the current on-disk content of recently read files
  (including the changed `dates.py`) to the compacted session. That is why `compact_long` never used
  the stale function even though the summary mentions it.
- The history is prepared, not lived: the "assistant" turns were written by me, not sampled from the
  model. It has no thinking blocks.
