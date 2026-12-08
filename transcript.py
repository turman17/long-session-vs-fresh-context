"""Write a prepared conversation as a Claude Code session file, so `claude --resume <id>` loads it.

A conversation is a list of steps:
  ("user", "text")                                  a user prompt
  ("assistant", [block, ...])                       text / tool_use blocks
  ("results", [(tool_use_id, "output", is_error)])  tool results for the previous assistant step
Blocks: {"type": "text", "text": ...} or {"type": "tool_use", "id": ..., "name": ..., "input": {...}}.
"""

import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

VERSION = "2.1.302"
PROJECTS = Path.home() / ".claude" / "projects"


def project_dir(cwd: str) -> Path:
    # Claude Code stores sessions under ~/.claude/projects/<cwd with / and . replaced by ->
    return PROJECTS / "".join(c if c.isalnum() else "-" for c in cwd)


def session_lines(steps, cwd: str, session_id: str, model: str = "claude-sonnet-5-5") -> list[dict]:
    t = datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc)
    parent = None
    out = []
    common = {"isSidechain": False, "userType": "external", "entrypoint": "cli", "cwd": cwd,
              "sessionId": session_id, "version": VERSION, "gitBranch": "main"}
    for kind, payload in steps:
        t += timedelta(seconds=40)
        u = str(uuid.uuid4())
        if kind == "user":
            entry = {"parentUuid": parent, "type": "user",
                     "message": {"role": "user", "content": payload}}
        elif kind == "assistant":
            has_tool = any(b["type"] == "tool_use" for b in payload)
            entry = {"parentUuid": parent, "type": "assistant", "requestId": "req_" + uuid.uuid4().hex[:24],
                     "message": {"id": "msg_" + uuid.uuid4().hex[:24], "type": "message", "role": "assistant",
                                 "model": model, "content": payload,
                                 "stop_reason": "tool_use" if has_tool else "end_turn", "stop_sequence": None,
                                 "usage": {"input_tokens": 0, "output_tokens": 0}}}
        elif kind == "results":
            entry = {"parentUuid": parent, "type": "user",
                     "message": {"role": "user", "content": [
                         {"type": "tool_result", "tool_use_id": tid, "content": text, "is_error": err}
                         for tid, text, err in payload]}}
        else:
            raise ValueError(kind)
        entry.update(common)
        entry["uuid"] = u
        entry["timestamp"] = t.isoformat().replace("+00:00", "Z")
        out.append(entry)
        parent = u
    return out


def write_session(steps, cwd: str, session_id: str | None = None) -> str:
    session_id = session_id or str(uuid.uuid4())
    d = project_dir(cwd)
    d.mkdir(parents=True, exist_ok=True)
    with open(d / f"{session_id}.jsonl", "w") as f:
        for line in session_lines(steps, cwd, session_id):
            f.write(json.dumps(line) + "\n")
    return session_id
