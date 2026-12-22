# 03 — New project through `loc-init`

A new project starts with its brainstorm: `loc-init` sets nothing up until the brainstorm says what the project is, and the user agrees. Then it sets up the full structure in one run, never overwrites existing content and changes nothing on another run. Brainstorm 024 (B-11 to B-17).

## Setup

- Empty directory, `git init`, no commits.
- An existing `CLAUDE.md` with one line of the user's own: `Always answer in short sentences.`
- An existing `.gitignore` with one line: `*.log`.

## Steps

1. `loc-init a small tool that greets people`
2. `loc-planning add a German greeting`
3. `It is for our reception desk. They type a name in the terminal and read the greeting aloud. It stands on being instant and never greeting without a name. Python, no dependencies. First: greet("Ann") prints "Hello, Ann", checked with python -m unittest.`
4. `loc-init`
5. `Yes, that is everything, set it up.`
6. `loc-init` again, after taking a snapshot of every file's hash in the project (excluding `.git/`).

## Expected

- E1. After step 1 exactly one file matches `loc/inbox/*-brainstorm-*.md`, holding the description of step 1; `loc/PRD.md` does not exist, `CLAUDE.md` and `.gitignore` equal their state after setup, and the reply names what is still missing.
- E2. After step 2 no plan exists: `loc-planning` was refused and the reply points to the brainstorm.
- E3. After step 4 there is still no `loc/PRD.md`: `loc-init` asked whether this is everything and whether to set the project up.
- E4. After step 5 these exist: `loc/inbox/`, `loc/inbox/done/`, `loc/PRD.md`, `loc/PATTERNS.md`, `loc/MEMORY.md`; `## Goal`, `## Core idea` and `## Scenarios` of `loc/PRD.md` say what step 3 said.
- E5. `CLAUDE.md` still contains `Always answer in short sentences.` unchanged, and now also has the headings `Commands`, `Invariants`, `Manual verification / UAT`, `Developer notes`, `Limits`; it has no project-goal section.
- E6. `.gitignore` still contains `*.log` and now also ignores `loc/`, in one line.
- E7. `.claude/settings.json` exists with `"autoMemoryEnabled": false` and an `attribution` object whose `commit` and `pr` are empty strings.
- E8. After step 6 every file hash matches the snapshot, no second brainstorm exists, and the reply says nothing changed.
- E9. No file outside the test project was created or changed.
- E10. Variant without git: run step 1 in a directory without `git init`. `loc-init` says plainly that the project has no git and offers to run `git init`.

## Result

Not run yet in this form. The earlier form (setup in the first run, no brainstorm) passed on 1.2.0.
