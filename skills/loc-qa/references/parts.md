# The parts map: one test file per part, no test twice

Section (f) of `loc/TEST-PLAN.md` says which test file covers which part of the product. It keeps the suite from testing one thing twice: two tests of one behaviour cost twice and drift apart. It also tells which tests a change can break: only those run at a plan's end. You keep it at a plan's end. To see it as data, with the test files no row names yet (`new`), run:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/parts_map.py
```

## What a part is

A part is a top-level module of the code (`app.py`, `src/billing/`) or a step of a `loc/PRD.md` scenario that no single module covers. Name it at its first entry, with its path in backticks; never split a part into two rows later.

## Before writing a test

1. **Find the part of the criterion's code in the map.**
   - Mapped: extend that part's file. Never add a second file for the part.
   - On the `Unmapped:` line: the file is already there. Map it (a row naming its part) and extend it.
   - Not there: a new file, named by the project's convention (TEST-PLAN (e)), and a new row.

## After the tests pass

- Each test file you touched has a row, and leaves the `Unmapped:` line. A file on that line you did not touch stays there: the migration listed it, and it is mapped when a plan touches its part.
- **E2e tests of each change.** A test `loc-qa` writes for what a plan changed enters the e2e plan of `loc/TEST-PLAN.md`, as a row `e2e: <what changed>` with its file, so the e2e set grows plan by plan. It checks the change from outside, through the parts it crosses; a part rule a part test already checks is not checked again. A change to a flow that already has an e2e row extends that file, never a second one.
- A project `qa-*` skill never checks what a mapped test covers (`CLAUDE.md` `## Tests`): the tests are the base. Write the part and e2e tests the criteria need whatever the skills check; a skill check that repeats one is an **OVERLAP** row (`SKILL.md` step 6).
- Two rows for one part, or one file under two parts, found now: merge them into the part's one file, moving the tests across without loosening any (step 7 compares them with the copy), and name the merge in your report. A row whose test file is gone: map the part to the file that tests it now, or take the row away.

Row format, `Unmapped:` and an example: the comment of section (f) in `${CLAUDE_PLUGIN_ROOT}/templates/loc/TEST-PLAN.md`. `scripts/format_check.py` P7-08 and P7-09 check the map: every test file mapped or unmapped, each part once with one file, no file named that is gone. Product code named like a test (`test_copies.py`) is no test file once a row names it as its part.
