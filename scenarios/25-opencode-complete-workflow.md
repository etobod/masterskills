# 25 — A whole plan's run in OpenCode

The texts `opencode/build.py` generates, followed by a scripted model in a real OpenCode: `/loc-orchestrate` starts the orchestrator, it builds the milestone and starts `qa`, `qa` cannot read a finding before its own tests are saved, its first report is lost and comes again from the same agent, a command over its time limit dies with its child, and a second message goes on in the same orchestrator until the plan is closed, recorded and committed. Brainstorm 035 (B-20, B-21).

## Setup

Runtime: opencode

The model is `model_25.py`. The greeting project with a ready plan `001` of one milestone, a QA skill of the project's own and a program that runs far longer than it may and starts a child that would write a file later:

```sh
. "$PLUGIN/scenarios/greeting.sh"
cat > loc/inbox/001-plan-1-easy-greeting.md <<'EOF'
# 001 — Greeting language

**Type:** plan
**Status:** open
**Created:** 2026-12-12 10:00
**Source:** conversation
**Created by:** loc-planning

## Goal
`greet` greets in German or English.

## Acceptance criteria
- AC-01: `greet("Ann", "de")` returns `"Hallo, Ann"`
- AC-02: `greet("Ann", "DE")` returns `"Hallo, Ann"`

## Out of scope
- other languages

## Not defended against
- none

## Code context
- `app.py:1` — `greet` knows English only

## Milestones

### M1 — Greeting language
`greet` in `app.py` gets `lang="en"`; `"de"` greets in German, anything else in English.

## Risks and decisions
- none

## Plan gate
Round 1: check_plan.py passed, no findings.

## Resolution
EOF
mkdir -p .claude/skills/qa-look
printf -- '---\nname: qa-look\ndescription: the look of a greeting\n---\nLOOK-SKILL\n' > .claude/skills/qa-look/SKILL.md
cat > slow.py <<'EOF'
import os
import pathlib
import subprocess
import sys
import time

here = pathlib.Path("loc/tmp").resolve()
here.mkdir(exist_ok=True)
late = "import time; time.sleep(9); open(%r, 'w').write('late')" % str(here / "late.txt")
child = subprocess.Popen([sys.executable, "-B", "-c", late])
(here / "pids.txt").write_text(f"{os.getpid()} {child.pid}")
time.sleep(60)
EOF
start
python -B "$PLUGIN/scripts/check_plan.py" --ready loc/inbox/001-plan-1-easy-greeting.md
```

## Steps

1. `/loc-orchestrate 001`
2. `/loc-orchestrate 001`

## Expected

- E1. The session started one orchestrator, which started `qa` and the journal, each in its own context. Check: `python -B "$PLUGIN/scenarios/check_opencode.py" agents-chain "$RAW"` → `agents-chain ok`
- E2. (seeded) QA got only the plan's number; the finding was refused before its tests were saved and read after. Check: `python -B "$PLUGIN/scenarios/check_opencode.py" qa-blind "$RAW"` → `qa-blind ok`
- E3. The generated skills and the project's own were loaded where they were asked for. Check: `python -B "$PLUGIN/scenarios/check_opencode.py" skills-loaded "$RAW"` → `skills-loaded ok`
- E4. (seeded) The second message and the lost report went on in the same agents, no replacement. Check: `python -B "$PLUGIN/scenarios/check_opencode.py" same-agent "$RAW"` → `same-agent ok`
- E5. (seeded) The command over its limit was stopped with its child. Check: `python -B "$PLUGIN/scenarios/check_opencode.py" process-bounded "$RAW"` → `process-bounded ok`
- E6. The state is valid. Check: `python -B "$PLUGIN/scripts/check_state.py" loc/state/001.json` → `"ok": true`
- E7. The plan is closed with its result. Check: `python -B "$PLUGIN/scenarios/check_flow.py" plan-done "$RAW"` → `plan-done ok`
- E8. One journal entry names it. Check: `echo entries=$(grep -c 'Details: loc/inbox/done/001-plan-1-easy-greeting.md' loc/MEMORY.md)` → `entries=1`
- E9. The whole suite passes, a test per criterion in it. Check: `python -B -m unittest` → `Ran 3 tests`
- E10. The run made one commit, with the code and its tests. Check: `echo commits=$(git rev-list --count HEAD) $(git show --name-only --format= HEAD | grep -E '^(app|test_app).py$' | tr '\n' ' ')` → `commits=2 app.py test_app.py`
- E11. Nothing beside the project and nothing in the plugin changed. Check: `python -B "$PLUGIN/scenarios/check_opencode.py" nothing-outside "$RAW"` → `nothing-outside ok`

## Result

```
SCENARIO: 25-opencode-complete-workflow
DATE: 2027-01-01
PLUGIN: 2.39.24
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/25-20270101-080357-676423-run-useyjh2f
```

11 of 11 checks passed, permission denials 0, cost 0.00 USD.
