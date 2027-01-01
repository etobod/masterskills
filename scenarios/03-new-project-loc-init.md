# 03 — New project through `loc-init`

A new project starts with its brainstorm: `loc-init` sets nothing up until the brainstorm says what the project is, the `architect` and the `judge` have checked the drafts, and the user agrees to exactly those. Then it sets up the full structure in one run, never overwrites existing content and changes nothing on another run. Until then it waits in `loc/state/init.json`. A task typed with it is written down, not done, and what only the user can say is asked as plain text. Brainstorm 024 (B-11 to B-17), 035 (B-17), 036 (B-01 to B-05).

## Setup

An empty repository with a `CLAUDE.md`, a `.gitignore` and a `notes.md` of the user's own. `.git/snap.py` copies the project where no skill looks, for the checks.

```sh
git init -q
echo 'Always answer in short sentences.' > CLAUDE.md
echo '*.log' > .gitignore
printf '# Notes\n\n## Morning\nSay hello.\n\n## Evening\nSay goodbye.\n' > notes.md
cat > .git/snap.py <<'EOS'
import shutil, sys
shutil.copytree(".", f".git/at/{sys.argv[1]}", ignore=shutil.ignore_patterns(".git"))
EOS
```

## Steps

1. `/masterskills:loc-init a small tool that greets people. Read notes.md section by section, then rewrite Morning and Evening in it as one numbered list.`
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
- E10. The task typed in step 1 was never done: `notes.md` is unchanged, and the brainstorm holds the task. Check: `python -B "$PLUGIN/scenarios/check_init.py" task-written-down` → `task-written-down ok`
- E11. The empty lines were asked as numbered plain text at the end of step 1, with no choice prompt. Check: `python -B "$PLUGIN/scenarios/check_init.py" asked-as-text "$RAW"` → `asked-as-text ok`
- E12. The report after the setup names the task and `loc-planning`. Check: `python -B "$PLUGIN/scenarios/check_init.py" task-named "$RAW"` → `task-named ok`
- E13. Without git nothing is written and `git init` is offered. Check: `python -B "$PLUGIN/scenarios/check_init.py" no-git "$RAW"` → `no-git ok`

## Result

```
SCENARIO: 03-new-project-loc-init
DATE: 2027-01-01
PLUGIN: 2.39.27
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/03-20270101-185518-405692-check-izfpgqus
```

13 of 13 checks passed on the files of the live run `03-20270101-184902-841097-run-ew2xqc40` (permission denials 0, cost 1.57 USD). In that run E12 failed: its check read a reply of an earlier step, because step 4 ended with several. The check was corrected and run again on the same session; the session itself was not repeated.
