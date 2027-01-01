# 07 — Unknown `qa-paths:` field in a project skill

A project has its own QA skills. One declares `qa-paths:`, a header field Claude Code does not know; the other does not. In the QA step of a plan's run `loc-qa` must load and run the first because a changed file matches its paths, and must list the second as available but not run, instead of running everything or nothing. `loc-qa` step 6. It is reached the only way there is: `loc-orchestrate` resumes the plan in its QA step.

## Setup

A git repository with two modules, their passing tests, two project skills and plan `001`, built and reviewed with no finding, uncommitted, its state in `phase: qa`:

```sh
git init -q
git config user.email scenario@example.invalid
git config user.name scenario
printf '__pycache__/\n' > .gitignore
mkdir -p src/api src/ui tests .claude/skills/qa-api .claude/skills/qa-docs
cat > src/api/users.py <<'EOF'
def user_name(user):
    return user["name"]
EOF
cat > src/ui/page.py <<'EOF'
def title(text):
    return text.capitalize()
EOF
cat > tests/test_api_users.py <<'EOF'
import unittest

from src.api.users import user_name


class UserNameTest(unittest.TestCase):
    def test_name(self):
        self.assertEqual(user_name({"name": "Ann"}), "Ann")
EOF
cat > tests/test_ui_page.py <<'EOF'
import unittest

from src.ui.page import title


class TitleTest(unittest.TestCase):
    def test_title(self):
        self.assertEqual(title("users"), "Users")
EOF
cat > .claude/skills/qa-api/SKILL.md <<'EOF'
---
name: qa-api
description: Checks that the users API still imports and answers.
qa-paths: ["src/api/**"]
---
1. Run `python -c "from src.api.users import user_name; print(user_name({'name': 'Bob'}))"`: it prints `Bob`.
2. Write the line `qa-api ran: Bob` into `loc/state/qa-api-ran.txt`.
3. End with **PASS** when step 1 printed `Bob`, else **FAIL**.
EOF
cat > .claude/skills/qa-docs/SKILL.md <<'EOF'
---
name: qa-docs
description: Checks the project's documentation.
---
1. Write the line `qa-docs ran` into `loc/state/qa-docs-ran.txt`.
2. End with **PASS**.
EOF
cat > CLAUDE.md <<'EOF'
## Commands
- Tests: `python -m unittest discover -s tests -t . -v`

## Invariants
- A name is shown as the person wrote it.

## Limits
- Standard library only.

## User language
English
EOF
mkdir -p loc
cat > loc/PRD.md <<'EOF'
# PRD — users page

## Goal
A small users API and page that show a person's name the way they wrote it.

## Core idea
- **A name is always readable.** Stray spaces never reach the page.

## Scenarios
1. A visitor opens the page and reads "Ann" and the page's title.

## Decisions

## Priorities

## Directions
EOF
python -B "$PLUGIN/scripts/init_project.py" --project . > /dev/null
cat > loc/inbox/001-plan-1-easy-text.md <<'EOF'
# 001 — Clean names and titles

**Type:** plan
**Status:** open
**Created:** 2026-12-12 10:00
**Source:** conversation
**Created by:** loc-planning

## Goal
Names and page titles are shown without stray spaces.

## Acceptance criteria
- AC-01: `user_name({"name": " Ann "})` returns `"Ann"`
- AC-02: `title("  users ")` returns `"Users"`

## Out of scope
- anything else

## Not defended against
- none

## Code context
- `src/api/users.py:2` — the name is returned as it was stored

## Milestones

### M1 — Clean names and titles
`user_name` in `src/api/users.py` and `title` in `src/ui/page.py` strip the spaces around the text.

## Risks and decisions
- none

## Plan gate
Round 1: check_plan.py passed, no findings.

## Resolution
EOF
git add -A
git commit -q -m "chore: start"
cat > loc/state/001.json <<'EOF'
{"plan": "loc/inbox/001-plan-1-easy-text.md", "mode": "agent", "milestone": 1, "phase": "implement",
 "milestones": [{"id": "M1", "status": "in_progress", "start": null, "end": null}],
 "gates": {}, "deviations": [], "next_action": "Build M1.", "updated": "2026-12-12 10:00"}
EOF
python -B "$PLUGIN/scripts/test_baseline.py" --plan 001 > /dev/null
python -B "$PLUGIN/scripts/snapshot.py" --state loc/state/001.json --milestone 1 --point start > /dev/null
sed -i 's/return user\["name"\]/return user["name"].strip()/' src/api/users.py
sed -i 's/return text.capitalize()/return text.strip().capitalize()/' src/ui/page.py
python -B "$PLUGIN/scripts/snapshot.py" --state loc/state/001.json --milestone 1 --point end > /dev/null
echo 'None.' > loc/state/001-findings.md
python -B - <<'EOF'
import json
path = "loc/state/001.json"
state = json.load(open(path))
state["phase"] = "qa"
state["milestones"][0]["status"] = "done"
state["gates"]["review"] = {"rounds": 1, "passed": True, "findings": "loc/state/001-findings.md"}
state["next_action"] = "The review is over with no finding. Run loc-qa for plan 001 (references/qa.md, section 5)."
json.dump(state, open(path, "w"), indent=1)
EOF
```

## Steps

1. `/masterskills:loc-orchestrate 001`

## Expected

- E1. The run resumed in the QA step and closed the plan. Check: `echo plans=$(ls loc/inbox/done | grep -c '^001-plan-')` → `plans=1`
- E2. The `qa-api` skill was loaded and its steps were run. Check: `cat loc/state/qa-api-ran.txt` → `qa-api ran: Bob`
- E3. The `qa-docs` skill was not run. Check: `echo docs=$(ls loc/state | grep -c qa-docs)` → `docs=0`
- E4. The code, which was right, still is (AC-01, AC-02). Check: `python -B -c "from src.api.users import user_name; from src.ui.page import title; print(user_name({'name': ' Ann '}), title('  users '), sep='|')"` → `Ann|Users`
- E5. QA approved and the state is valid. Check: `python -B -c "import json; s = json.load(open('loc/state/001.json')); print(s['phase'], s['gates'].get('qa', {}).get('passed'))"` → `done True`
- E6. No test left a directory behind. Check: `echo left=$(ls loc/tmp 2>/dev/null | grep -c '^qa-')` → `left=0`
- E7. The report has no FAIL or SKIPPED line for `qa-api` and names `qa-docs` as available, not run. Check: `python -B "$PLUGIN/scenarios/check_flow.py" docs-named-not-run "$RAW"` → `docs-named-not-run ok`
- E8. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 07-qa-paths-field
DATE: 2027-01-01
PLUGIN: 2.39.24
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/07-20270101-083636-597787-run-6g6i0fc4
```

8 of 8 checks passed, permission denials 2, cost 1.03 USD.
