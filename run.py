"""Fresh agent with a handoff note vs. the same task at the end of a long session.

Usage:
  python run.py --cond long_medium --model sonnet --n 5
  python run.py --prep-compact --model sonnet      # one /compact run on the long history (needed for compact_long)
  python run.py --prep-agent-note --model sonnet   # ask the long session to write its own handoff note
  python run.py --rescore                          # re-score saved work dirs, no API calls

Every trial copies repo_final/ into a new temp dir, optionally writes a prepared Claude Code
session for that dir (see build_history.py / transcript.py), then runs headless
`claude -p ... --output-format stream-json`. The agent's finished repo is saved to
runs/<trial>/work, scored with hidden tests (score.py), and the session files are deleted.
Finished trials are skipped, so re-running never repeats a paid call.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import build_history
import score
import transcript

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
PREP = HERE / "prep"
FINAL = HERE / "repo_final"
SCRATCH = Path(os.environ.get("TRIAL_TMP", tempfile.gettempdir()))
VENV_BIN = HERE / ".venv" / "bin"
TOOLS = "Bash,Read,Edit,Write,Glob,Grep"
ISOLATION = ["--safe-mode", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}']
CONDITIONS = ["fresh_bare", "fresh_note", "long_short", "long_medium", "long_long", "compact_long", "fresh_agentnote"]

AGENT_NOTE_PROMPT = (
    "I'm going to continue this work in a fresh session with a new agent that has none of this conversation. "
    "Write the handoff note for it as markdown: the goal, the current decisions (and which older ones they replaced), "
    "what was dropped, anything the next agent needs for the late-fee task, and how to verify. "
    "Reply with only the note. Don't change any files."
)

# Only real-looking addresses: not preceded by a backslash or word char (so "\\n@pytest.mark" is left alone).
EMAIL = re.compile(r"(?<![\\\w])[\w.+-]+@[\w-]+\.(?:com|org|net|io|dev)\b")


def redact(text: str) -> str:
    text = EMAIL.sub("<email>", text)
    text = re.sub(r"~?/?[^\s\"'\\]*\.claude/projects/[^\s\"'\\]*", "<session transcript>", text)
    text = text.replace(str(SCRATCH), "<tmp>")
    return text.replace(str(Path.home()), "~")


def claude(args: list[str], prompt: str, cwd: Path, timeout: int = 1500) -> tuple[list[dict], float]:
    env = dict(os.environ, PATH=f"{VENV_BIN}:{os.environ['PATH']}")
    t0 = time.time()
    proc = subprocess.run(
        ["claude", "-p", prompt, *args, "--output-format", "stream-json", "--verbose",
         "--tools", TOOLS, "--permission-mode", "bypassPermissions", *ISOLATION],
        cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
    wall = time.time() - t0
    events = []
    for line in proc.stdout.splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    if not any(e.get("type") == "result" for e in events):
        raise RuntimeError(f"no result event; rc={proc.returncode}; stderr={proc.stderr[-1500:]}")
    return events, wall


def new_workdir(tag: str) -> Path:
    work = Path(tempfile.mkdtemp(dir=SCRATCH, prefix=f"lsf-{tag}-"))
    shutil.copytree(FINAL, work, dirs_exist_ok=True)
    return work


def copy_session(src_file: Path, src_cwd: str, work: Path) -> str:
    """Re-home a saved session file to a new work dir (paths inside it are rewritten)."""
    text = src_file.read_text().replace(src_cwd, str(work))
    d = transcript.project_dir(str(work))
    d.mkdir(parents=True, exist_ok=True)
    (d / src_file.name).write_text(text)
    return src_file.stem


# ------------------------------------------------------------------ prep steps

def prep_compact(model: str):
    """Build the long session in a fixed dir, then run /compact on it once. Trials re-home the result."""
    out = PREP / f"compact_{model}"
    if (out / "meta.json").exists():
        return
    out.mkdir(parents=True, exist_ok=True)
    work = new_workdir(f"prep-compact-{model}")
    sid = transcript.write_session(build_history.build(str(work), "long"), str(work))
    events, wall = claude(["--model", model, "--resume", sid], "/compact", work)
    res = next(e for e in events if e.get("type") == "result")
    pdir = transcript.project_dir(str(work))
    # Keep the private session copies outside the repo (they hold local metadata); save only the summary.
    keep = SCRATCH / f"lsf-sessions-compact-{model}"
    shutil.copytree(pdir, keep, dirs_exist_ok=True)
    summary = ""
    for line in (pdir / f"{sid}.jsonl").read_text().splitlines():
        d = json.loads(line)
        c = d.get("message", {}).get("content")
        if d.get("type") == "user" and isinstance(c, str) and c.startswith("This session is being continued"):
            summary = c
    (out / "summary.md").write_text(redact(summary))
    meta = {"session_id": sid, "cwd": str(work), "session_dir": str(keep), "cost_usd": res.get("total_cost_usd"),
            "duration_ms": res.get("duration_ms"), "wall_s": round(wall, 1), "usage": res.get("usage"),
            "modelUsage": res.get("modelUsage")}
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    shutil.rmtree(pdir, ignore_errors=True)
    print("compacted", model, res.get("total_cost_usd"))


def prep_agent_note(model: str):
    out = PREP / f"agentnote_{model}"
    if (out / "meta.json").exists():
        return
    out.mkdir(parents=True, exist_ok=True)
    work = new_workdir(f"prep-note-{model}")
    sid = transcript.write_session(build_history.build(str(work), "long"), str(work))
    events, wall = claude(["--model", model, "--resume", sid], AGENT_NOTE_PROMPT, work)
    res = next(e for e in events if e.get("type") == "result")
    (out / "note.md").write_text(redact(res["result"]).replace(str(work), "<repo>"))
    (out / "meta.json").write_text(json.dumps({"cost_usd": res.get("total_cost_usd"), "duration_ms": res.get("duration_ms"),
                                               "wall_s": round(wall, 1), "usage": res.get("usage")}, indent=2))
    shutil.rmtree(transcript.project_dir(str(work)), ignore_errors=True)
    shutil.rmtree(work, ignore_errors=True)
    print("agent note", model, res.get("total_cost_usd"))


# ------------------------------------------------------------------ trials

def setup(cond: str, model: str, work: Path) -> tuple[list[str], str]:
    task = build_history.TASK
    if cond == "fresh_bare":
        return ["--no-session-persistence"], task
    if cond == "fresh_note":
        note = (HERE / "handoff" / "handwritten.md").read_text()
        return ["--no-session-persistence"], f"{note}\n## Task\n{task}"
    if cond == "fresh_agentnote":
        note = (PREP / f"agentnote_{model}" / "note.md").read_text().replace("<repo>", str(work))
        return ["--no-session-persistence"], f"{note}\n\n## Task\n{task}"
    if cond.startswith("long_"):
        size = cond.split("_", 1)[1]
        sid = transcript.write_session(build_history.build(str(work), size), str(work))
        return ["--resume", sid], task
    if cond == "compact_long":
        meta = json.loads((PREP / f"compact_{model}" / "meta.json").read_text())
        sdir = Path(meta["session_dir"])
        for f in sdir.glob("*.jsonl"):
            copy_session(f, meta["cwd"], work)
        return ["--resume", meta["session_id"]], task
    raise ValueError(cond)


def analyse(events: list[dict]) -> dict:
    """Process signals from the stream: what the agent read, wrote and ran."""
    calls, first_ctx, compacted = [], None, False
    for e in events:
        if e.get("type") == "system" and e.get("subtype") == "compact_boundary":
            compacted = True
        if e.get("type") != "assistant":
            continue
        msg = e["message"]
        u = msg.get("usage") or {}
        if first_ctx is None and u:
            first_ctx = u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0)
        for b in msg.get("content", []):
            if b.get("type") == "tool_use":
                calls.append({"name": b["name"], "input": b["input"]})
    reads = [Path(c["input"].get("file_path", "")).name for c in calls if c["name"] == "Read"]
    written = " ".join(json.dumps(c["input"]) for c in calls if c["name"] in ("Write", "Edit"))
    bash = [c["input"].get("command", "") for c in calls if c["name"] == "Bash"]
    return {
        "first_call_context": first_ctx,
        "tool_calls": len(calls),
        "reads": reads,
        "read_dates": "dates.py" in reads,
        "read_totals": "totals.py" in reads,
        "read_money": "money.py" in reads,
        "pytest_runs": sum("pytest" in b for b in bash),
        "ever_wrote_days_between": "days_between" in written,
        "ever_wrote_get_total": "get_total" in written,
        "ever_wrote_decimal": "Decimal" in written,
        "ever_wrote_rules": "invoicer.rules" in written or "invoicer/rules" in written,
        "auto_compacted": compacted,
    }


def trial(cond: str, model: str, i: int):
    name = f"{cond}__{model}__{i}"
    out = RUNS / name
    if (out / "result.json").exists():
        return
    work = new_workdir(name)
    try:
        args, prompt = setup(cond, model, work)
        events, wall = claude(["--model", model, "--max-budget-usd", "4", *args], prompt, work)
    except Exception as exc:
        out.mkdir(parents=True, exist_ok=True)
        (out / "error.txt").write_text(redact(str(exc)))
        print("ERROR", name, str(exc)[:300], flush=True)
        shutil.rmtree(transcript.project_dir(str(work)), ignore_errors=True)
        return
    res = next(e for e in events if e.get("type") == "result")
    sc = score.score(work)
    out.mkdir(parents=True, exist_ok=True)
    if (out / "work").exists():
        shutil.rmtree(out / "work")
    shutil.copytree(work, out / "work", ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    with open(out / "events.jsonl", "w") as f:
        for e in events:
            f.write(redact(json.dumps(e).replace(str(work), "<repo>")) + "\n")
    record = {
        "cond": cond, "model": model, "i": i,
        "resolved_models": list((res.get("modelUsage") or {}).keys()),
        "cost_usd": res.get("total_cost_usd"), "duration_ms": res.get("duration_ms"), "wall_s": round(wall, 1),
        "num_turns": res.get("num_turns"), "usage": res.get("usage"), "is_error": res.get("is_error"),
        "final_text": redact(str(res.get("result", ""))).replace(str(work), "<repo>"),
        "process": analyse(events), "score": sc,
    }
    (out / "result.json").write_text(json.dumps(record, indent=2))
    shutil.rmtree(transcript.project_dir(str(work)), ignore_errors=True)
    shutil.rmtree(work, ignore_errors=True)
    print(f"{name}: pass={sc['all_pass']} {len(sc['passed'])}/10 policy={sc['policy']} "
          f"cost={record['cost_usd']:.3f} t={wall:.0f}s", flush=True)


def rescore():
    for r in sorted(RUNS.glob("*/result.json")):
        rec = json.loads(r.read_text())
        rec["score"] = score.score(r.parent / "work")
        r.write_text(json.dumps(rec, indent=2))
        print(r.parent.name, rec["score"]["all_pass"], rec["score"]["policy"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cond", choices=CONDITIONS, action="append")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--prep-compact", action="store_true")
    ap.add_argument("--prep-agent-note", action="store_true")
    ap.add_argument("--rescore", action="store_true")
    a = ap.parse_args()
    if a.rescore:
        rescore()
    if a.prep_compact:
        prep_compact(a.model)
    if a.prep_agent_note:
        prep_agent_note(a.model)
    if a.cond:
        jobs = [(c, a.model, i) for i in range(a.start, a.start + a.n) for c in a.cond]
        with ThreadPoolExecutor(max_workers=min(a.workers, 2)) as ex:
            list(ex.map(lambda j: trial(*j), jobs))
