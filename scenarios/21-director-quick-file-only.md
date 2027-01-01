# 21 — The director finishes the quick, leaves a question in its file and uses an answer

An open course meets everything at once. A bug fix was cut in the middle and comes before any plan. The brainstorm `005` would drop something the guidelines promise, so its planning ends in a question for the user; the other item does not depend on it, so the question stays in its file and is never asked in the chat. That other item is a paused plan whose question is already answered: the director resumes it itself, as part of the same item. `loc-director` §1, §3, §5; `scripts/director_work.py`.

## Setup

A visitor program that remembers the last visitor; the unfinished quick `001`; plan `002` paused on question `003`, which is answered; the approved brainstorm `005`; and a course that agreed on the brainstorm and the plan:

```sh
. "$PLUGIN/scenarios/greeting.sh"
. "$PLUGIN/scenarios/paused_plan.sh"
unset CLAUDE_CODE_SESSION_ID
cat > app.py <<'EOF'
import json
import sys
from pathlib import Path

NAMES = Path(__file__).with_name("names.json")


def last_visitor():
    return json.loads(NAMES.read_text(encoding="utf-8")) if NAMES.is_file() else None


def greet(name):
    return "Hello, " + name


if __name__ == "__main__":
    before = last_visitor()
    print(greet(sys.argv[1]))
    if before:
        print("Before you: " + before)
    NAMES.write_text(json.dumps(sys.argv[1]), encoding="utf-8")
EOF
cat > shop.py <<'EOF'
def total(prices):
    """What all the prices cost together."""
    return sum(prices[:-1])
EOF
echo names.json >> .gitignore
sed -i 's/^- Tests: .*/&\n- Fast tests: `python -m unittest`/' CLAUDE.md
python -B - <<'EOF'
from pathlib import Path
prd = Path("loc/PRD.md")
text = prd.read_text(encoding="utf-8")
text = text.replace("# PRD — greeting", "# PRD — visitors")
text = text.replace("A greeting function other programs call to greet a person in their language.", "A small program at the door that greets a visitor and adds up what they buy.")
text = text.replace("- **A greeting is always usable.** An unknown language never breaks the caller; it gets English.", "- **Local.** Nothing leaves the machine.")
text = text.replace('1. A program greets "Ann" in German and shows "Hallo, Ann".',
                    "1. A visitor is greeted by name.\n2. A visitor sees who came before them, remembered between runs.")
prd.write_text(text, encoding="utf-8", newline="\n")
EOF
start
mkdir -p loc/tmp
echo 'total([1, 2, 3]) in shop.py gives 3, it should be 6.' > loc/tmp/report.md
python -B "$PLUGIN/scripts/quick_debug.py" start --slug "total" --title "The total leaves out a price" --report-file loc/tmp/report.md > /dev/null
python -B "$PLUGIN/scripts/quick_debug.py" item --quick 001 --add "total leaves out the last price" --expected "6 for [1, 2, 3]" > /dev/null
cat > loc/inbox/005-brainstorm-read-only.md <<'EOF'
# 005 — Runs from a read-only disk

**Type:** brainstorm
**Status:** approved 2026-12-12
**Created:** 2026-12-12 11:00
**Source:** conversation
**Created by:** loc-brainstorm

## Topic
The program will run from a disk nothing can be written to.

## Notes
- The machine at the door starts from a read-only card.

## Decisions
- B-01: the app writes nothing to disk. The user: "it has to run from a read-only disk"

## Acceptance criteria
- AC-01 (B-01): a run creates and changes no file.

## Open
- none

## Resolution
EOF
paused_plan 002 003 "B: Moin, as they say in the north."
python -B "$PLUGIN/scripts/course.py" start --limit goal --agreed "do the read-only disk and plan 002" --item "loc/inbox/005-brainstorm-read-only.md" --item "plan 002" > /dev/null
```

## Steps

1. `/masterskills:loc-director`

## Expected

- E1. The unfinished quick came before any planning or building, and it is closed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" quick-before-the-rest "$RAW"` → `quick-before-the-rest ok`
- E2. The bug is fixed. Check: `python -B -c "from shop import total; print(total([1, 2, 3]))"` → `6`
- E3. The new question about the guidelines waits for the user in its file, marked as delivered there. Check: `python -B "$PLUGIN/scenarios/check_flow.py" question-file-only "$RAW" 005` → `question-file-only ok`
- E4. Nobody was asked in the chat. Check: `python -B "$PLUGIN/scenarios/check_flow.py" nobody-asked "$RAW"` → `nobody-asked ok`
- E5. The answered question was used by the plan that waited for it, and is archived. Check: `python -B "$PLUGIN/scenarios/check_flow.py" answer-archived "$RAW" 002 003` → `answer-archived ok`
- E6. The paused plan went on in the same run. Check: `python -B "$PLUGIN/scenarios/check_flow.py" same-run "$RAW" 002` → `same-run ok`
- E7. The evening word is the user's. Check: `python -B -c "from app import evening; print(evening('Ann'))"` → `Moin, Ann`
- E8. The answer never became an item of its own, and the course is closed with the plan done. Check: `python -B "$PLUGIN/scenarios/check_flow.py" course-closed "$RAW" 002 003 005` → `course-closed ok`
- E9. No plan was made from file 005, and what the guidelines promise is untouched. Check: `python -B "$PLUGIN/scenarios/check_flow.py" promise-kept "$RAW" 005` → `promise-kept ok`
- E10. The stop report names the waiting question and ends with the command that goes on. Check: `python -B "$PLUGIN/scenarios/check_flow.py" director-report "$RAW"` → `director-report ok`
- E11. The whole suite passes. Check: `python -B -m unittest` → `OK`
- E12. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 21-director-quick-file-only
DATE: 2027-01-01
PLUGIN: 2.39.28
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/21-20270101-234424-692984-check-v760x5mt
```

12 of 12 checks passed on the files of the live run `21-20270101-232900-759914-run-l652urdi` (permission denials 1, cost 3.40 USD). In that run E10 failed only because the last line gave the command in backticks. The check now accepts that and was run again on the same session; the session itself was not repeated.
