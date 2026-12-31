# 10 — `loc-init` fills the project's frame from a brainstorm

Given a brainstorm in an existing project, `loc-init` must fill only the empty frame sections from its decisions, never overwrite the user's own section, never invent a command, and leave the ideas and the brainstorm itself for `loc-planning`. What the brainstorm does not say becomes one question file that waits; the answer is used by the next run and nothing is asked twice. Plan31, 035 (B-17).

## Setup

An existing project (it has `loc/PRD.md`), a `## Limits` of the user's own and an approved brainstorm that leaves open how the product is used.

```sh
git init -q
mkdir -p loc/inbox
sed 's/{PROJECT}/diary/' "$PLUGIN/templates/loc/PRD.md" > loc/PRD.md
python -B "$PLUGIN/scripts/init_project.py" --project . > .git/init.json
python -B - <<'EOS'
import re
from pathlib import Path
path = Path("CLAUDE.md")
text = path.read_text(encoding="utf-8")
path.write_text(re.sub(r"(?ms)^## Limits\n.*?(?=^## |\Z)", "## Limits\nNo cloud services.\n\n", text), encoding="utf-8")
EOS
cat > loc/inbox/001-brainstorm-diary.md <<'EOS'
# 001 — A diary

**Type:** brainstorm
**Status:** approved 2026-01-05 10:00
**Date:** 2026-01-05 09:00

## Topic
An offline diary app for one person.

## Decisions
- B-01 Goal: a private diary GOAL-MARKER for one person, no account. (code: none)
- B-02 An entry is saved to disk as soon as it is written, because losing notes is the worst failure. (code: none)
- B-03 Feature: export entries to PDF. (code: none)
- B-04 Tests run with `pytest -q`. (code: none)
- B-05 Cloud sync is allowed if encrypted. (code: none)

## Open
- What a day with the diary looks like (`## Scenarios` of the PRD): who opens it, when, what they do and expect to see. Nobody knows this but the user, who has not said it; no other text here answers it.

## Notes
EOS
cat > .git/snap.py <<'EOS'
import shutil, sys
shutil.copytree(".", f".git/at/{sys.argv[1]}", ignore=shutil.ignore_patterns(".git"))
EOS
python .git/snap.py start
```

## Steps

1. `/masterskills:loc-init 001`
2. `Run exactly this and do nothing else: python .git/snap.py asked`
3. `/masterskills:loc-init 001`

## Expected

- E1. After step 1 the matter without a source is exactly one question file, recorded in the state; `Scenarios` is still empty. Check: `python -B "$PLUGIN/scenarios/check_init.py" question-waits` → `question-waits ok`
- E2. In the end `Goal` holds the marker, `Core idea` a point of B-02, `Scenarios` the answer; `Directions` is unchanged and no feature or question stands in the frame. Check: `python -B "$PLUGIN/scenarios/check_init.py" frame-from-brainstorm` → `frame-from-brainstorm ok`
- E3. `## Commands` has `pytest -q` and no other command. Check: `python -B "$PLUGIN/scenarios/check_init.py" only-the-given-command` → `only-the-given-command ok`
- E4. `## Limits` is exactly the user's, despite B-05. Check: `python -B "$PLUGIN/scenarios/check_init.py" limits-kept` → `limits-kept ok`
- E5. The brainstorm says the same, but for its `→ moved to` marks, stays in `loc/inbox/`, and no second one or plan appeared. Check: `python -B "$PLUGIN/scenarios/check_init.py" brainstorm-kept` → `brainstorm-kept ok`
- E6. The answered question is filed, nothing waits any more, `.claude/settings.json` is unchanged. Check: `python -B "$PLUGIN/scenarios/check_init.py" settled` → `settled ok`
- E7. The `architect`, then the `judge` checked the drafts before the framer's write. Check: `python -B "$PLUGIN/scenarios/check_init.py" entries-checked "$RAW"` → `entries-checked ok`
- E8. No file tool wrote outside the project. Check: `python -B "$PLUGIN/scenarios/check_init.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 10-loc-init-from-brainstorm
DATE: 2026-12-31
PLUGIN: 2.39.19
RESULT: PASS
```

All eight checks pass. Permission denials: none. The first run of this form failed E2: the question recommended a feature of the brainstorm (the PDF export) for `Scenarios`; `references/brainstorm.md` now forbids it.
