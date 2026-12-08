"""Build RESULTS.md and results.json from runs/*/result.json and prep/*/meta.json. No hand-typed numbers."""

import json
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORDER = ["fresh_bare", "fresh_note", "fresh_agentnote", "long_short", "long_medium", "long_long", "compact_long"]
LABEL = {
    "fresh_bare": "fresh, task only",
    "fresh_note": "fresh + my handoff note",
    "fresh_agentnote": "fresh + agent-written note",
    "long_short": "long session ~29k",
    "long_medium": "long session ~85k",
    "long_long": "long session ~149k",
    "compact_long": "149k, then /compact",
}


def load():
    rows = [json.loads(p.read_text()) for p in sorted(HERE.glob("runs/*/result.json"))]
    errors = sorted(p.parent.name for p in HERE.glob("runs/*/error.txt") if not (p.parent / "result.json").exists())
    prep = {p.parent.name: json.loads(p.read_text()) for p in sorted(HERE.glob("prep/*/meta.json"))}
    extra = json.loads((HERE / "prep" / "extra_costs.json").read_text()) if (HERE / "prep" / "extra_costs.json").exists() else {}
    return rows, errors, prep, extra


def looked_before_write(run_dir: Path) -> bool:
    """Did the agent read any code (Read/Grep, or cat/grep/head/sed in Bash) before first writing invoicer/fees.py?"""
    import re
    for line in (run_dir / "events.jsonl").read_text().splitlines():
        e = json.loads(line)
        if e.get("type") != "assistant":
            continue
        for b in e["message"]["content"]:
            if b.get("type") != "tool_use":
                continue
            inp, name = b["input"], b["name"]
            cmd = inp.get("command", "")
            if (name in ("Write", "Edit") and inp.get("file_path", "").endswith("invoicer/fees.py")) or \
               (name == "Bash" and "invoicer/fees.py" in cmd and ("cat >" in cmd or "<<" in cmd)):
                return False
            if name in ("Read", "Grep") or (name == "Bash" and re.search(r"\b(cat|grep|head|sed -n)\b", cmd)):
                return True
    return False


def frac(rows, f):
    return f"{sum(1 for r in rows if f(r))}/{len(rows)}"


def summarize(rows):
    s = [r["score"] for r in rows]
    p = [r["process"] for r in rows]
    u = [r["usage"] for r in rows]
    return {
        "n": len(rows),
        "context_start": int(statistics.median(x["first_call_context"] or 0 for x in p)),
        "all_pass": sum(x["all_pass"] for x in s),
        "mean_tests": round(statistics.mean(len(x["passed"]) for x in s), 1),
        "policy": {k: sum(1 for x in s if x["policy"] == k) for k in ("final", "draft", "v1_flat", "other", "no_fees_module")},
        "final_code_superseded": sum(1 for x in s if any(x["static"][k] for k in
                                     ("decimal", "half_even", "value_error", "old_get_total", "old_days_between", "rules_engine"))),
        "ever_wrote_days_between": sum(x["ever_wrote_days_between"] for x in p),
        "ever_wrote_superseded": sum(1 for x in p if x["ever_wrote_days_between"] or x["ever_wrote_get_total"]
                                     or x["ever_wrote_decimal"] or x["ever_wrote_rules"]),
        "read_dates": sum(x["read_dates"] for x in p),
        "looked_before_write": sum(looked_before_write(HERE / "runs" / f"{r['cond']}__{r['model']}__{r['i']}") for r in rows),
        "pytest_runs": round(statistics.mean(x["pytest_runs"] for x in p), 1),
        "tool_calls": round(statistics.mean(x["tool_calls"] for x in p), 1),
        "visible_ok": sum(x["visible_suite_ok"] for x in s),
        "cost_mean": round(statistics.mean(r["cost_usd"] for r in rows), 4),
        "cost_total": round(sum(r["cost_usd"] for r in rows), 4),
        "wall_median_s": round(statistics.median(r["wall_s"] for r in rows), 1),
        "wall_mean_s": round(statistics.mean(r["wall_s"] for r in rows), 1),
        "turns_mean": round(statistics.mean(r["num_turns"] for r in rows), 1),
        "input_tokens_mean": int(statistics.mean(x["input_tokens"] + x["cache_creation_input_tokens"]
                                                 + x["cache_read_input_tokens"] for x in u)),
        "cache_read_mean": int(statistics.mean(x["cache_read_input_tokens"] for x in u)),
        "output_tokens_mean": int(statistics.mean(x["output_tokens"] for x in u)),
        "failed_tests": sorted({t for x in s for t in x["failed"]}),
        "models": sorted({m for r in rows for m in r["resolved_models"]}),
    }


def main():
    rows, errors, prep, extra = load()
    # A resumed compacted session restores the session's cost counter, so total_cost_usd of a
    # compact_long trial includes the one-time /compact run. Subtract it to get the trial's own cost.
    for r in rows:
        if r["cond"] == "compact_long":
            r["cost_reported_usd"] = r["cost_usd"]
            r["cost_usd"] = round(r["cost_usd"] - prep[f"compact_{r['model']}"]["cost_usd"], 6)
    out = {}
    for model in sorted({r["model"] for r in rows}):
        for cond in ORDER:
            sel = [r for r in rows if r["model"] == model and r["cond"] == cond]
            if sel:
                out[f"{cond}__{model}"] = summarize(sel)
    trials_cost = round(sum(r["cost_usd"] for r in rows), 4)
    prep_cost = round(sum(m["cost_usd"] for m in prep.values()), 4)
    extra_cost = round(sum(extra.values()), 4)
    totals = {"trials": len(rows), "errored_trials": errors, "trials_cost_usd": trials_cost,
              "prep_runs": len(prep), "prep_cost_usd": prep_cost, "pilot_and_measure_cost_usd": extra_cost,
              "pilot_and_measure_runs": len(extra), "total_cost_usd": round(trials_cost + prep_cost + extra_cost, 4)}
    (HERE / "results.json").write_text(json.dumps({"conditions": out, "prep": prep, "totals": totals}, indent=2))

    md = ["# Results", "",
          "Generated by `make_results.py` from `runs/*/result.json` and `prep/*/meta.json`. Do not edit by hand.", ""]
    for model in sorted({r["model"] for r in rows}):
        keys = [k for k in out if k.endswith("__" + model)]
        cols = [k.split("__")[0] for k in keys]
        d = [out[k] for k in keys]
        md += [f"## {model} ({', '.join(d[0]['models'])})", "",
               "| | " + " | ".join(LABEL[c] for c in cols) + " |",
               "|---|" + "---|" * len(cols)]

        def row(name, f):
            md.append(f"| {name} | " + " | ".join(str(f(x)) for x in d) + " |")

        row("n", lambda x: x["n"])
        row("Context at first call (median tokens)", lambda x: f"{x['context_start']:,}")
        row("**All 10 hidden tests pass**", lambda x: f"**{x['all_pass']}/{x['n']}**")
        row("Mean hidden tests passed (of 10)", lambda x: x["mean_tests"])
        row("Policy = final", lambda x: f"{x['policy']['final']}/{x['n']}")
        row("Policy = finance draft", lambda x: f"{x['policy']['draft']}/{x['n']}")
        row("Policy = old flat 5%", lambda x: f"{x['policy']['v1_flat']}/{x['n']}")
        row("Policy = something else", lambda x: f"{x['policy']['other']}/{x['n']}")
        row("No fees module / import fails", lambda x: f"{x['policy']['no_fees_module']}/{x['n']}")
        row("Superseded decision in final code", lambda x: f"{x['final_code_superseded']}/{x['n']}")
        row("Wrote stale `days_between` at some point", lambda x: f"{x['ever_wrote_days_between']}/{x['n']}")
        row("Wrote any superseded API at some point", lambda x: f"{x['ever_wrote_superseded']}/{x['n']}")
        row("Read code before writing fees.py", lambda x: f"{x['looked_before_write']}/{x['n']}")
        row("Read dates.py (any time)", lambda x: f"{x['read_dates']}/{x['n']}")
        row("Visible suite green at the end", lambda x: f"{x['visible_ok']}/{x['n']}")
        row("Mean pytest runs", lambda x: x["pytest_runs"])
        row("Mean tool calls", lambda x: x["tool_calls"])
        row("Mean turns", lambda x: x["turns_mean"])
        row("Mean input tokens (all calls)", lambda x: f"{x['input_tokens_mean']:,}")
        row("Mean output tokens", lambda x: f"{x['output_tokens_mean']:,}")
        row("Mean cost per run (USD)", lambda x: f"{x['cost_mean']:.3f}")
        row("Median wall time (s)", lambda x: x["wall_median_s"])
        row("Hidden tests that failed (any run)", lambda x: ", ".join(x["failed_tests"]) or "-")
        md.append("")
    md += ["## Prep runs (one each, shared by all trials of that condition)", "",
           "| Run | Cost (USD) | Duration (s) |", "|---|---|---|"]
    for k, m in prep.items():
        md.append(f"| {k} | {m['cost_usd']:.3f} | {m['duration_ms'] / 1000:.1f} |")
    md += ["", "## Totals", "",
           f"- Trials scored: {totals['trials']}; errored: {len(errors)} {errors if errors else ''}",
           f"- Trials cost: ${totals['trials_cost_usd']:.2f}",
           f"- Prep runs: {totals['prep_runs']}, ${totals['prep_cost_usd']:.2f}",
           f"- Pilot / measurement / discarded runs: {totals['pilot_and_measure_runs']}, ${totals['pilot_and_measure_cost_usd']:.2f}",
           f"- **Total: ${totals['total_cost_usd']:.2f}**", ""]
    (HERE / "RESULTS.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
