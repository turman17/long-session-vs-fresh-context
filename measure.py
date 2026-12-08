"""Measure the real token size of each prepared history: resume it with haiku and ask for a one-word reply."""
import json, subprocess, sys, tempfile, shutil
from pathlib import Path
import build_history, transcript

ISO = ["--safe-mode", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}']
SCRATCH = Path(sys.argv[1])

def ctx(sizes):
    out = {}
    for size in sizes:
        work = Path(tempfile.mkdtemp(dir=SCRATCH, prefix=f"m-{size}-"))
        shutil.copytree(build_history.FINAL, work, dirs_exist_ok=True)
        args = ["claude", "-p", "Reply with just OK. Don't use tools.", "--model", "haiku", "--output-format", "json",
                "--permission-mode", "bypassPermissions", *ISO]
        if size != "none":
            sid = transcript.write_session(build_history.build(str(work), size), str(work))
            args += ["--resume", sid]
        else:
            args += ["--no-session-persistence"]
        d = json.loads(subprocess.run(args, cwd=work, capture_output=True, text=True).stdout)
        u = d["usage"]
        out[size] = {"context": u["input_tokens"] + u["cache_creation_input_tokens"] + u["cache_read_input_tokens"],
                     "cost": d["total_cost_usd"], "result": d["result"][:40]}
        print(size, out[size], flush=True)
    return out

if __name__ == "__main__":
    print(json.dumps(ctx(sys.argv[2:])))
