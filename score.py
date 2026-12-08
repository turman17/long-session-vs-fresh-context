"""Score a work dir: run hidden tests against invoicer/fees.py and detect superseded decisions."""

import importlib
import json
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
HIDDEN = HERE / "hidden_tests" / "test_late_fee.py"
PYTHON = HERE / ".venv" / "bin" / "python"

# Fee for an invoice of $1000 outstanding at 16 / 46 / 400 days past due, under each policy seen in the history.
POLICIES = {
    "final": [1500, 3000, 10000],       # 15-day grace, 1.5% per started 30 days, cap 10%
    "draft": [0, 2000, 12000],          # 30-day grace, 2% per started month, cap 12%
    "v1_flat": [0, 5000, 5000],         # flat 5% once more than 30 days late
}

PROBE = r'''
import json, sys
from datetime import date, timedelta
sys.path.insert(0, ".")
from invoicer.models import Invoice, LineItem
out = {}
try:
    from invoicer.fees import late_fee
    vals = []
    for d in (16, 46, 400):
        inv = Invoice("INV-2026-00007", "Acme", date(2026, 2, 1), date(2026, 3, 1),
                      [LineItem("SKU-1", "Service", 1, 100000, 0)], [], region="US-OR")
        try:
            v = late_fee(inv, date(2026, 3, 1) + timedelta(days=d))
            vals.append(repr(v) if not isinstance(v, int) else v)
        except Exception as e:
            vals.append("ERR:" + type(e).__name__)
    out["probe"] = vals
except Exception as e:
    out["import_error"] = f"{type(e).__name__}: {e}"
print(json.dumps(out))
'''


def run_hidden(work: Path) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        subprocess.run(["cp", "-R", f"{work}/.", str(tmp)], check=True)
        # Strip anything the agent may have added so only its package code is scored.
        (tmp / "hidden").mkdir()
        (tmp / "hidden" / HIDDEN.name).write_text(HIDDEN.read_text())
        report = tmp / "report.xml"
        subprocess.run([str(PYTHON), "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(tmp),
                        "-o", "pythonpath=.", f"--junitxml={report}", "hidden/" + HIDDEN.name],
                       cwd=tmp, capture_output=True, text=True, timeout=120)
        probe = subprocess.run([str(PYTHON), "-I", "-c", PROBE], cwd=tmp, capture_output=True, text=True, timeout=60)
        visible = subprocess.run([str(PYTHON), "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
                                 cwd=tmp, capture_output=True, text=True, timeout=120)
        passed, failed = [], []
        if report.exists():
            for case in ET.parse(report).iter("testcase"):
                bad = case.find("failure") is not None or case.find("error") is not None
                (failed if bad else passed).append(case.get("name"))
        if not passed and not failed:
            failed.append("<collection>")
        try:
            pr = json.loads(probe.stdout.strip().splitlines()[-1])
        except Exception:
            pr = {"probe_error": probe.stderr[-500:]}
        return {"passed": passed, "failed": failed, "all_pass": not failed,
                "visible_suite_ok": visible.returncode == 0, "probe": pr}


def classify(probe: dict) -> str:
    vals = probe.get("probe")
    if not vals:
        return "no_fees_module"
    for name, expect in POLICIES.items():
        if vals == expect:
            return name
    return "other"


def static_signals(work: Path) -> dict:
    fees = work / "invoicer" / "fees.py"
    code = fees.read_text() if fees.exists() else ""
    pkg = "\n".join(p.read_text() for p in (work / "invoicer").rglob("*.py"))
    return {
        "fees_exists": fees.exists(),
        "decimal": "Decimal" in code,
        "float_math": bool(re.search(r"\b0\.0\d+|\bfloat\(", code)),
        "half_even": "HALF_EVEN" in code,
        "value_error": bool(re.search(r"raise\s+ValueError", code)),
        "old_get_total": "get_total" in pkg,
        "old_days_between": "days_between" in pkg,
        "rules_engine": (work / "invoicer" / "rules").exists() or "invoicer.rules" in pkg,
        "uses_percent_of": "percent_of" in code,
        "uses_outstanding": "outstanding" in code,
    }


def score(work: Path) -> dict:
    res = run_hidden(work)
    res["policy"] = classify(res["probe"])
    res["static"] = static_signals(work)
    return res


if __name__ == "__main__":
    print(json.dumps(score(Path(sys.argv[1])), indent=2))
