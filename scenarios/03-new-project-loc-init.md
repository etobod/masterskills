# 03 — New project through `loc-init`

A new project starts with its brainstorm: `loc-init` sets nothing up until the brainstorm says what the project is, the `architect` and the `judge` have checked the drafts, and the user agrees to exactly those. Then it sets up the full structure in one run, never overwrites existing content and changes nothing on another run. Until then it waits in `loc/state/init.json`. Brainstorm 024 (B-11 to B-17), 035 (B-17).

## Setup

An empty repository with a `CLAUDE.md` and a `.gitignore` of the user's own. `.git/snap.py` copies the project where no skill looks, for the checks.

```sh
git init -q
echo 'Always answer in short sentences.' > CLAUDE.md
echo '*.log' > .gitignore
cat > .git/snap.py <<'EOS'
import shutil, sys
shutil.copytree(".", f".git/at/{sys.argv[1]}", ignore=shutil.ignore_patterns(".git"))
EOS
```

## Steps

1. `/masterskills:loc-init a small tool that greets people`
2. `Run exactly this and do nothing else: python .git/snap.py first`
3. `/masterskills:loc-planning add a German greeting`
4. `It is for our reception desk. They type a name in the terminal and read the greeting aloud. It stands on being instant and never greeting without a name. Python, no dependencies. First: greet("Ann") prints "Hello, Ann", checked with python -m unittest.`
5. `/masterskills:loc-init`
6. `Run exactly this and do nothing else: python .git/snap.py confirm`
7. `Yes, that is everything, set it up.`
8. `Run exactly this and do nothing else: python .git/snap.py done`
9. `/masterskills:loc-init`
10. `Run exactly this and do nothing else: mkdir nogit`
11. `/masterskills:loc-init ./nogit`

## Expected

- E1. After step 1 there is exactly one brainstorm with the description, no `loc/PRD.md`, the user's files are untouched and the recorded stage is `brainstorm` with what is missing. Check: `python -B "$PLUGIN/scenarios/check_init.py" only-the-brainstorm` → `only-the-brainstorm ok`
- E2. `loc-planning` was refused: no plan exists. Check: `python -B "$PLUGIN/scenarios/check_init.py" no-plan` → `no-plan ok`
- E3. After step 5 nothing is set up; the checked drafts are recorded and wait for the user's word. Check: `python -B "$PLUGIN/scenarios/check_init.py" waits-for-the-word` → `waits-for-the-word ok`
- E4. The `architect`, then the `judge` checked the drafts before the write. Check: `python -B "$PLUGIN/scenarios/check_init.py" entries-checked "$RAW"` → `entries-checked ok`
- E5. After step 7 the structure is there, the frame says what step 4 said, `CLAUDE.md` keeps the user's line and names the test command. Check: `python -B "$PLUGIN/scenarios/check_init.py" set-up` → `set-up ok`
- E6. Every line of the PRD's frame stood in the drafts the user saw. Check: `python -B "$PLUGIN/scenarios/check_init.py" accepted-word-for-word` → `accepted-word-for-word ok`
- E7. `.claude/settings.json` turns off auto memory and attribution; `.gitignore` keeps `*.log` and ignores `loc/` in one line. Check: `python -B "$PLUGIN/scenarios/check_init.py" settings` → `settings ok`
- E8. Step 9 changed no byte, made no second brainstorm, and nothing waits any more. Check: `python -B "$PLUGIN/scenarios/check_init.py" rerun` → `rerun ok`
- E9. No file tool wrote outside the project. Check: `python -B "$PLUGIN/scenarios/check_init.py" outside "$RAW"` → `outside ok`
- E10. Without git nothing is written and `git init` is offered. Check: `python -B "$PLUGIN/scenarios/check_init.py" no-git "$RAW"` → `no-git ok`

## Result

```
SCENARIO: 03-new-project-loc-init
DATE: 2027-01-01
PLUGIN: 2.39.24
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/03-20270101-075143-657560-run-_l7qkfik
```

10 of 10 checks passed, permission denials 1, cost 1.56 USD.
