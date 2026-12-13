# The parts map: one test file per part, no test twice

Section (f) of `loc/TEST-PLAN.md` says which test file covers which part of the product. It keeps the suite from testing one thing twice: two tests of one behaviour cost twice in every run and drift apart. You keep it in the QA step. To see it as data, with the test files no row names yet (`new`), run:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/parts_map.py
```

## What a part is

A part is a top-level module of the code (`app.py`, `src/billing/`) or a step of a `loc/PRD.md` scenario that no single module covers. Name it at its first entry, with its path in backticks; never split a part into two rows later.

## Before writing a test

1. **Read the project's `qa-*` skills** (`.claude/skills/qa-*/SKILL.md`): what each checks and its `qa-paths:`. A test of yours leaves out what such a skill checks (`CLAUDE.md` `## Tests`), and a part whose path matches its `qa-paths:` names it under `Left to`.
2. **Find the part of the criterion's code in the map.**
   - Mapped: extend that part's file. Never add a second file for the part.
   - On the `Unmapped:` line: the file is already there. Map it (a row naming its part) and extend it.
   - Not there: a new file, named by the project's convention (TEST-PLAN (e)), and a new row.

## After the tests pass

- Each test file you touched has a row, and leaves the `Unmapped:` line. A file on that line you did not touch stays there: the migration listed it, and it is mapped when a plan touches its part.
- **One e2e test per PRD scenario**, once the scenario works, which means each of its steps has a passing mapped part test. Write it as an `e2e: scenario <n>` row, with one file that runs the scenario's flow across the parts and checks only what the part tests cannot see: the parts working together, not each part's rules again. A scenario that has an e2e row gets no second one: extend the file. A scenario with a step no part test covers yet gets no e2e test yet.
- Two rows for one part, or one file under two parts, found now: merge them into the part's one file, moving the tests across without loosening any (step 3 compares them with the copy), and name the merge in the QA file.

Row format, `Unmapped:` and an example: the comment of section (f) in `${CLAUDE_PLUGIN_ROOT}/templates/loc/TEST-PLAN.md`. `scripts/format_check.py` P7-08 and P7-09 check the map: every test file mapped or unmapped, each part once with one file, and the `qa-*` skills named.
