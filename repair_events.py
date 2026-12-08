"""One-off repair for events.jsonl files written before the redaction fix.

The first email regex also matched "n@pytest.mark.parametrize" inside JSON-escaped code ("\\n@pytest..."),
which turned "\\n@pytest.mark.parametrize(" into "\\<email>(" and broke the JSON. Scores and process
signals were computed before redaction, so only this archive file is affected. This restores the
decorator by its context: "<email>(" -> parametrize, otherwise -> fixture. Lines that still don't
parse are reported.
"""
import json
from pathlib import Path

for f in sorted(Path(__file__).parent.glob("runs/*/events.jsonl")):
    lines, fixed, bad = [], 0, 0
    for line in f.read_text().splitlines():
        try:
            json.loads(line)
        except json.JSONDecodeError:
            line = line.replace("\\<email>(", "\\n@pytest.mark.parametrize(").replace("\\<email>", "\\n@pytest.fixture")
            fixed += 1
            try:
                json.loads(line)
            except json.JSONDecodeError:
                bad += 1
        lines.append(line)
    if fixed:
        f.write_text("\n".join(lines) + "\n")
        print(f.parent.name, "repaired lines:", fixed, "still bad:", bad)
