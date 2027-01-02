# A plan paused on a question, for a setup that has sourced greeting.sh: M1 (German) is built, M2 waits for a word only the
# user can choose. `paused_plan <plan> <question> [<answer>]` after `start`; with an answer the question is hot, without one
# it is the user's.
paused_plan() {
  python -B - "$@" <<'EOF'
import json
import sys
from pathlib import Path

plan, question, answer = sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ""
inbox = Path("loc/inbox")
waits = inbox / f"{question}-{'' if answer else 'U-'}question-evening-word.md"
Path("loc/TEST-PLAN.md").write_text("""# TEST-PLAN

## (a) Layers

| Layer | Command | Type | When |
|---|---|---|---|
| unit | `python -m unittest -v` | gate | in `loc-qa`, what the change touches |

## (b) What is tested
- `greet`: the words of each language.

## (e) How tests are written
- `unittest`, in `test_app.py`, plain assertions.

## (f) Parts map

| Part | Test file | Scenarios |
|---|---|---|
| `app.py` greeting | `test_app.py` | 1 |

Unmapped: none
""", encoding="utf-8", newline="\n")
(inbox / f"{plan}-plan-1-easy-evening.md").write_text(f"""# {plan} — German and the evening

**Type:** plan
**Status:** open
**Created:** 2026-12-12 10:00
**Source:** conversation
**Created by:** loc-planning

## Goal
The door greets in German, and in the evening with the word the house uses.

## Acceptance criteria
- AC-01: `greet("Ann", "de")` returns `"Hallo, Ann"`
- AC-02: `evening("Ann")` returns the evening word the user chose in question {question}, a comma, a space and the name

## Out of scope
- Any other language.

## Not defended against
- none

## Code context
- `app.py:1` — `greet` knows English only

## Milestones

### M1 — German
`greet` in `app.py` gets `lang="en"`; `"de"` greets in German, anything else in English.

### M2 — The evening
`evening(name)` in `app.py` greets with the word of question {question}.

## Risks and decisions
- The evening word is the house's own: only the user knows it.

## Plan gate
Round 1: check_plan.py passed, no findings.

## Resolution
""", encoding="utf-8", newline="\n")
waits.write_text(f"""# {question} — Which word greets in the evening?

**Type:** question
**Status:** open
**Created:** 2026-12-12 10:30
**Source:** loc/inbox/{plan}-plan-1-easy-evening.md
**Recommended by:** architect (Decide)
**Next action:** the user chooses; then M2 of plan {plan}

## Question
Which word should the door say in the evening?

## Context
It is the house's own way of speaking, so the code cannot answer it.

## Options
- **A (recommended)** — "Guten Abend", the usual one.
- **B** — "Moin", as they say in the north.

## Where it came up
M2 of plan {plan}.

## Resolution
{answer}
""".rstrip() + "\n", encoding="utf-8", newline="\n")
Path(f"loc/state/{plan}.json").write_text(json.dumps({
    "plan": f"loc/inbox/{plan}-plan-1-easy-evening.md", "mode": "agent", "started_by": "user", "milestone": 1, "phase": "implement",
    "milestones": [{"id": "M1", "status": "in_progress", "start": None, "end": None},
                   {"id": "M2", "status": "pending", "start": None, "end": None}],
    "gates": {}, "deviations": [], "next_action": "Build M1.", "updated": "2026-12-12 10:00"}, indent=1), encoding="utf-8")
EOF
  python -B "$PLUGIN/scripts/test_baseline.py" --plan "$1" > /dev/null
  python -B "$PLUGIN/scripts/snapshot.py" --state "loc/state/$1.json" --milestone 1 --point start > /dev/null
  python -B - <<'EOF'
from pathlib import Path
app = Path("app.py")
old = 'def greet(name):\n    return "Hello, " + name\n'
text = app.read_text(encoding="utf-8")
assert old in text
app.write_text(text.replace(old, 'def greet(name, lang="en"):\n    return ("Hallo, " if lang == "de" else "Hello, ") + name\n'),
               encoding="utf-8", newline="\n")
EOF
  python -B "$PLUGIN/scripts/snapshot.py" --state "loc/state/$1.json" --milestone 1 --point end > /dev/null
  python -B - "$@" <<'EOF'
import json
import sys
from pathlib import Path

plan, question, answer = sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ""
path = Path(f"loc/state/{plan}.json")
state = json.loads(path.read_text(encoding="utf-8"))
state["milestones"][0]["status"] = "done"
state["milestone"] = 2
state["deviations"] = [{"milestone": "M1", "rule": 1, "note": "The German word stands in the same line as the English one; no table for two words."}]
state["questions"] = [{"file": f"loc/inbox/{question}-U-question-evening-word.md", "ask": "Which word greets in the evening?"}]
state["next_action"] = f"After the answer to question {question}: take the start snapshot of M2 and build evening(name) with that word."
path.write_text(json.dumps(state, indent=1, ensure_ascii=False), encoding="utf-8")
EOF
  python -B "$PLUGIN/scripts/check_state.py" "loc/state/$1.json" > /dev/null
}
