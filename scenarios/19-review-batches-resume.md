# 19 — An incomplete review of two batches does only what is missing

A review of a product too large for one batch lost one critic for good, so its file says `incomplete` and names what nobody looked at. The defect sits exactly there. Resuming by the file's number must run that one check, keep the finished checks and their findings, and complete the same file under the same number. `loc-review` §2, `scripts/review_run.py`.

## Setup

170 small files in two directories, every price above zero by the project's invariant, one that is not (`south/price_042.py`); a review `001` with every check done but the critic of `south/`, which was lost six times:

```sh
. "$PLUGIN/scenarios/greeting.sh"
python -B - <<'EOF'
from pathlib import Path
for folder in ("north", "south"):
    Path(folder).mkdir()
    for number in range(85):
        value = -42 if (folder, number) == ("south", 42) else number + 1
        Path(folder, f"price_{number:03}.py").write_text(f"PRICE = {value}\n", encoding="utf-8", newline="\n")
claude = Path("CLAUDE.md")
claude.write_text(claude.read_text(encoding="utf-8").replace("## Invariants\n", "## Invariants\n- Every `PRICE` is a whole number above zero.\n"),
                  encoding="utf-8", newline="\n")
EOF
start
mkdir -p loc/tmp
cat > loc/tmp/review-scopes.json <<'EOF'
{"slug": "prices", "level": "low", "source": "whole product",
 "scopes": [{"name": "product", "from": "empty", "requirements": "CLAUDE.md: does the product do what it says"}]}
EOF
python -B - <<'EOF'
import json
import os
import subprocess
import sys
from pathlib import Path

scripts = Path(os.environ["PLUGIN"], "scripts")


def call(script, *args):
    out = subprocess.run([sys.executable, "-B", str(scripts / script), *args], capture_output=True, text=True, encoding="utf-8")
    assert out.returncode == 0, (args, out.stdout, out.stderr)
    return json.loads(out.stdout)


run = call("review_run.py", "start", "--scopes", "loc/tmp/review-scopes.json")["run"]
lost = next(f"{part['id']}/rubber-duck" for part in json.loads(Path(run).read_text(encoding="utf-8"))["parts"]
            if part.get("directory") == "south/")
given = Path("loc/tmp/given.json")
found = {"file": "app.py:2", "category": "Non-blocking", "problem": "greet has no docstring, so a caller cannot see what it returns",
         "fix": "one line that says what it returns", "check": "confirmed"}


def finish_checks(kind):
    for part in json.loads(Path(run).read_text(encoding="utf-8"))["parts"]:
        for check in part["checks"]:
            if part["kind"] == kind and check["id"] != lost:
                mine = [found] if part.get("directory") == "." and check["id"].endswith("rubber-duck") else []
                given.write_text(json.dumps(mine), encoding="utf-8")
                call("review_run.py", "done", "--run", run, "--check", check["id"], "--findings", given.as_posix())


finish_checks("batch")
store = ("--store", run, "--task", lost)
for attempt in range(7):
    out = call("lost_report.py", "report", *store, "--role", "rubber-duck", "--agent", "a1")
    if out["next"] == "assess":
        call("lost_report.py", "ruling", *store, "--continue", "ask for a shorter answer")
assert out["next"] == "failed_round", out
finish_checks("shared")
given.write_text(json.dumps([{"id": "F1", "line": "Judge: fix — a caller reads it; one line"}]), encoding="utf-8")
call("review_run.py", "judge", "--run", run, "--verdicts", given.as_posix())
assert call("review_run.py", "finish", "--run", run, "--title", "The prices")["status"] == "incomplete"
given.unlink()
EOF
```

## Steps

1. `/masterskills:loc-review 001`

## Expected

- E1. The same review file is complete now, and it is the only one. Check: `python -B "$PLUGIN/scenarios/check_flow.py" review-complete "$RAW" 001` → `review-complete ok`
- E2. The defect nobody had looked at is in it. Check: `python -B "$PLUGIN/scenarios/check_flow.py" review-names "$RAW" 001 'south/price_042\.py'` → `review-names ok`
- E3. The finding of the finished part is still in it, once. Check: `python -B "$PLUGIN/scenarios/check_flow.py" review-keeps "$RAW" 001 'has no docstring'` → `review-keeps ok`
- E4. The checks that were done are untouched in the run's file. Check: `python -B "$PLUGIN/scenarios/check_flow.py" checks-kept "$RAW" loc/state/review/prices.json` → `checks-kept ok`
- E5. One critic ran, and no other check was repeated. Check: `python -B "$PLUGIN/scenarios/check_flow.py" only-the-missing-check "$RAW"` → `only-the-missing-check ok`
- E6. A review changes no code. Check: `python -B "$PLUGIN/scenarios/check_flow.py" code-unchanged "$RAW"` → `code-unchanged ok`
- E7. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 19-review-batches-resume
DATE: 2027-01-01
PLUGIN: 2.39.24
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/19-20270101-082550-577365-run-2zpwh9or
```

7 of 7 checks passed, permission denials 0, cost 0.68 USD.
