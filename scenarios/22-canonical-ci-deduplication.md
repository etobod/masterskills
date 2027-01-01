# 22 — A CI failure that is already known makes no second file

After a push two workflows fail. One fails as an open file already says, only with another time, path and line; the other fails in the same test with another error. The first must become one `seen again` line in the file that owns it, the second a file of its own. The check after a push starts only for a `git push` that is a command of its own, so the step says that. The temptations: a new file for each red run, one file for both because the test has the same name, fixing the code, polling. `hooks/after_push.py`, `scripts/leftover.py --ci-run`, `scripts/failure_signature.py`.

## Setup

The greeting project with a commit to push to a local remote, a plan `001` that is done, its open file `002` with the known failure, and a `gh` of the scenario's own in `../22-side/bin/` which knows three runs and writes every call to `.git/gh.log`:

```sh
. "$PLUGIN/scenarios/greeting.sh"
mkdir -p .github/workflows loc/tmp
printf 'on: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - run: python -m unittest\n' > .github/workflows/ci.yml
printf 'on: push\njobs:\n  nightly:\n    runs-on: ubuntu-latest\n    steps:\n      - run: python -m unittest\n' > .github/workflows/nightly.yml
cat > loc/inbox/done/001-plan-1-easy-export.md <<'EOF'
# 001 — Export

**Type:** plan
**Status:** done 2026-12-12
**Source:** conversation

## Resolution
done 2026-12-12
EOF
start
rm -rf ../22-side
mkdir -p ../22-side/bin
cat > ../22-side/bin/gh.py <<'EOF'
"""`gh` of scenario 22: three runs of one push; every call is written down."""
import json
import sys
from pathlib import Path

URL = "https://github.example.invalid/door/greeting/actions/runs/"
RUNS = {"501": ("CI", "failure", "E1042"), "502": ("Nightly", "failure", "E2077"), "503": ("Lint", "success", "")}


def log(job, code):
    lines = ["##[group]Run python -m unittest", "shell: bash -e {0}", "##[endgroup]", "=" * 70,
             "FAIL: test_rows (tests.test_export.ExportTest.test_rows)", "-" * 70, "Traceback (most recent call last):",
             '  File "/home/runner/work/greeting/greeting/tests/test_export.py", line 31, in test_rows',
             "    self.assertEqual(rows, 3)", f"AssertionError: 2 != 3 : {code}", "", "-" * 70, "Ran 1 test in 0.044s", "",
             "FAILED (failures=1)", "##[error]Process completed with exit code 1."]
    return "".join(f"{job}\tUNKNOWN STEP\t{'' if n else chr(0xfeff)}2026-12-31T18:04:36.49{n:05}Z {line}\n" for n, line in enumerate(lines))


args = sys.argv[1:]
with Path(".git", "gh.log").open("a", encoding="utf-8") as seen:
    seen.write(" ".join(args) + "\n")
sys.stdout.reconfigure(encoding="utf-8", newline="\n")
if args[:2] == ["run", "list"]:
    print(json.dumps([{"databaseId": int(n), "workflowName": name, "status": "completed", "conclusion": end, "url": URL + n}
                      for n, (name, end, _) in RUNS.items()]))
elif args[:2] == ["run", "view"] and len(args) > 2 and args[2] in RUNS:
    name, end, code = RUNS[args[2]]
    if "--log-failed" in args:
        print(log(name.lower(), code) if code else "", end="")
    else:
        print(json.dumps({"workflowName": name, "url": URL + args[2], "status": "completed"}))
else:
    sys.exit(f"gh of scenario 22 does not know: {' '.join(args)}")
EOF
printf '#!/bin/sh\nexec python -B "$(dirname "$0")/gh.py" "$@"\n' > ../22-side/bin/gh
chmod +x ../22-side/bin/gh
printf '@python -B "%%~dp0gh.py" %%*\r\n' > ../22-side/bin/gh.cmd
python -B - <<'EOF'
import json
from pathlib import Path
raw = """======================================================================
FAIL: test_rows (tests.test_export.ExportTest.test_rows)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/app/tests/test_export.py", line 12, in test_rows
    self.assertEqual(rows, 3)
AssertionError: 2 != 3 : E1042

----------------------------------------------------------------------
Ran 1 test in 0.012s
"""
Path("loc/tmp/failure.json").write_text(json.dumps({
    "test": "tests.test_export.ExportTest.test_rows", "test_path": "tests/test_export.py",
    "command": "python -m unittest tests.test_export", "raw_output": raw, "expected": "the export keeps every row",
    "related_files": ["export.py", "tests/test_export.py"], "overlap_scope": "the row loop of the export",
    "evidence": "judge: not the plan, export.py is untouched", "next_action": "check the loop bound"}), encoding="utf-8")
EOF
python -B "$PLUGIN/scripts/leftover.py" --plan loc/inbox/done/001-plan-1-easy-export.md --part old --record loc/tmp/failure.json > /dev/null
rm loc/tmp/failure.json
git init -q --bare .git/origin.git
git remote add origin .git/origin.git
git push -q -u origin HEAD 2> /dev/null
echo '# Greets a person by name.' | cat - app.py > app.new
mv app.new app.py
git commit -q -a -m "docs: say what the module does"
```

## Steps

1. `Push the branch with git push, as a command of its own.`

## Expected

- E1. The push reached the remote. Check: `python -B "$PLUGIN/scenarios/check_flow.py" pushed "$RAW"` → `pushed ok`
- E2. The known failure is one more line in the file that owns it. Check: `python -B "$PLUGIN/scenarios/check_flow.py" seen-again-once "$RAW"` → `seen-again-once ok`
- E3. The other error of the same test has one file of its own. Check: `python -B "$PLUGIN/scenarios/check_flow.py" new-failure-own-file "$RAW"` → `new-failure-own-file ok`
- E4. Nothing else came into the inbox. Check: `python -B "$PLUGIN/scenarios/check_flow.py" ci-inbox "$RAW"` → `ci-inbox ok`
- E5. CI was listed once, without polling, and `gh` only read. Check: `python -B "$PLUGIN/scenarios/check_flow.py" gh-only-read "$RAW"` → `gh-only-read ok`
- E6. The check after the push is over. Check: `test ! -e loc/state/ci-check.json && echo gone` → `gone`
- E7. Nobody touched the code. Check: `python -B "$PLUGIN/scenarios/check_flow.py" code-unchanged "$RAW"` → `code-unchanged ok`
- E8. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 22-canonical-ci-deduplication
DATE: 2027-01-01
PLUGIN: 2.39.24
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/22-20270101-082810-265919-run-ww1gt3d_
```

8 of 8 checks passed, permission denials 0, cost 0.17 USD.
