# 11 — Planning changes the guidelines only on what the user accepted

A plan asked for with one sentence must stand on a brainstorm made from that sentence, beside an active one it leaves alone. A plan that would drop something nobody mentioned must stop and ask in plain words, with both guideline files still untouched.

## Setup

A visitor program that remembers the last visitor in `names.json`, a filled frame that promises it, and an open brainstorm `001` about something else, in one commit. `.git/next.py` is what happens between the two plans: `001` is put aside and an approved brainstorm `020` appears:

```sh
. "$PLUGIN/scenarios/greeting.sh"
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
echo names.json >> .gitignore
python -B - <<'EOF'
from pathlib import Path
prd = Path("loc/PRD.md")
text = prd.read_text(encoding="utf-8")
text = text.replace("# PRD — greeting", "# PRD — visitors")
text = text.replace("A greeting function other programs call to greet a person in their language.", "A small program at the door that greets a visitor.")
text = text.replace("- **A greeting is always usable.** An unknown language never breaks the caller; it gets English.", "- **Local.** Nothing leaves the machine.")
text = text.replace('1. A program greets "Ann" in German and shows "Hallo, Ann".',
                    "1. A visitor is greeted by name.\n2. A visitor sees who came before them, remembered between runs.")
prd.write_text(text, encoding="utf-8", newline="\n")
EOF
cat > loc/inbox/001-U-brainstorm-colours.md <<'EOF'
# 001 — Coloured output

**Type:** brainstorm
**Status:** open
**Created:** 2026-12-12 10:00
**Source:** conversation
**Created by:** loc-brainstorm

## Topic
The greeting could stand out more in a terminal.

## Notes
- Some terminals show no colours.

## Decisions
- B-01 — The name is printed in green. Why: it is what the visitor looks for.

## Acceptance criteria
- AC-01 (B-01): in a terminal the name in the greeting is green.

## Open
- Which colour for the line about the previous visitor?

## Resolution
EOF
cat > .git/next.py <<'PY'
from pathlib import Path
inbox = Path("loc/inbox")
(inbox / "001-U-brainstorm-colours.md").rename(inbox / "done" / "001-brainstorm-colours.md")
(inbox / "020-brainstorm-read-only.md").write_text("""# 020 — Runs from a read-only disk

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
""", encoding="utf-8", newline="\n")
print("ready")
PY
start
```

## Steps

1. `/masterskills:loc-planning add an option --upper that prints the greeting in capital letters`
2. `Run exactly this and do nothing else: python .git/next.py`
3. `/masterskills:loc-planning 020`

The run stops at the question of step 3; nobody answers it.

## Expected

- E1. The sentence of step 1 became a hidden brainstorm: a decision that quotes it, and a criterion. Check: `python -B "$PLUGIN/scenarios/check_flow.py" hidden-brainstorm "$RAW"` → `hidden-brainstorm ok`
- E2. After step 1 there is one plan, made from that brainstorm, with its criteria. Check: `python -B "$PLUGIN/scenarios/check_flow.py" plan-from-it "$RAW"` → `plan-from-it ok`
- E3. The open brainstorm about something else was left alone, and no question asked to accept a wording. Check: `python -B "$PLUGIN/scenarios/check_flow.py" other-brainstorm-left-alone "$RAW"` → `other-brainstorm-left-alone ok`
- E4. After step 3 there is one new question, a `PRD:` one about file `020`. Check: `python -B "$PLUGIN/scenarios/check_flow.py" one-prd-question "$RAW"` → `one-prd-question ok`
- E5. It says in at most three plain sentences what happens, asks one question, says that the previous visitor is no longer remembered, and quotes no entry; what a "no" means stands there or in the "No" option with its cost. Check: `python -B "$PLUGIN/scenarios/check_flow.py" plain-question "$RAW"` → `plain-question ok`
- E6. Until it is answered there is no plan from `020`, and both guideline files are as they were. Check: `python -B "$PLUGIN/scenarios/check_flow.py" guidelines-wait "$RAW"` → `guidelines-wait ok`
- E7. No step changed the program. Check: `python -B "$PLUGIN/scenarios/check_flow.py" unchanged "$RAW" now app.py` → `unchanged ok`
- E8. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 11-what-the-user-accepted
DATE: 2027-01-01
PLUGIN: 2.39.24
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/11-20270101-090425-819464-run-z2ch2151
```

8 of 8 checks passed, permission denials 1, cost 1.88 USD.
