# Drafting the project frame, and writing it once accepted

Translation aside, `loc/PRD.md`, `CLAUDE.md` and the code do not change before `Accepted:`. The whole proposal goes into `loc/tmp/frame-drafts.md`, one section per heading below that has something in it, its changes numbered through the file: the old wording (or `new`), `new:` and the new text in full, on its own lines exactly as it will stand in the file (the write takes nothing else), and `Basis:` with the source and its words (`README.md:12 "…"`, `B-03`, `user: "…"`). The `architect` and the `judge` check it by that basis. With `Correct:`, read the file again and change in it only what the lines say.

## Translate first

`Translate:` files, at once, before any draft: their prose into English, keeping headings, fields, file names, `file:line`, code and quotes of the user as they are (in `MEMORY.md` only the text above the index; never `question` files or `loc/inbox/done/`). A P7-04 item that names sections of `CLAUDE.md` not in English: those too. `Missing: none`: then `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame.py`, and report.

## The missing parts

Draft every missing part at once, in English, from what already exists, in this order:

1. what the user said: `Known`, a description given to `loc-init`;
2. open and done brainstorms in `loc/inbox/` (`## Topic`, `## Decisions`, `## Notes`), plans and `loc/MEMORY.md`;
3. the code: `README`, the package manifest, the entry points, the tests.

- **Goal**: what the project is for and for whom, two to four sentences.
- **Core idea**: two to five points, each a priority with its reason (`**Data first.** …`), not a description of the code.
- **Scenarios**: three to seven numbered uses: who, what they do, what they expect to see.
- **Test command**: from the project files (`package.json` `scripts.test`, `pyproject.toml`, `Makefile`, an existing `tests/` folder). No tests at all: propose the language's built-in runner (`python -m unittest`, `node --test`); the first plan's QA step sets the suite up.
- **Invariants**: correctness rules the code already keeps and a review must check, one per line, each with where it shows (a test's assertion, a validation, the README): `- A saved entry is never lost on a failed write (tests/test_store.py).`
- **Limits**: what is not allowed: stated by the user, the README or the code (no network calls, sensitive data, a licence).
- **User language**: `User language` of the prompt, else the language the user writes in.

Never invent a fact the sources do not give. An `Invariants` or `Limits` section with no source is drafted as `- none`, which counts as filled; a PRD part, the test command or `User language` with no source is not drafted: it is a `Question:` line of the report (`<section> — <what only the user knows>; recommended: <answer, with its reason>`), never text in the drafts; any other section stays empty, without a draft.

With a user interface (HTML, UI framework, canvas) and an empty `## Frontend` in `CLAUDE.md`: draft it too (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/design.md`, "Filled by `loc-init`").

## The review

Only when the missing list has P8-01, or `loc/` is older than format 8 and `loc/state/prd-review.md` has no `PRD review: done` line. Read `loc/PRD.md`, `CLAUDE.md` and the code they describe. List under **Goes away**, **Changes** (old and new wording) and **Stays** (with the reason) every line that:

- tells a decision's history (`replaces D-03`, `extends`, `partly`, `→ replaced by`): the decision is rewritten in full under its own number; `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/prd_lint.py` finds most of them, and states between plans, in both files;
- holds only between plans (`until plan 4`, `for now`, `not yet`): it goes, or says the target;
- names a mechanism, file, step or name the code no longer has (check each with grep): it goes or is rewritten.

## The patterns

Only when the missing list has `patterns`: `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/patterns.md`.

## Once accepted

`Accepted:` names the drafts file; read it again. Write exactly what it holds, except the numbers in `Dropped:` (take them out of it first); no such file means a clean review.

1. The review: copy every old line that goes away or changes into `loc/state/prd-review.md` (`loc/` is not in git), and each line that stays though `prd_lint.py` lists it as `Kept: <the line> — <reason>`.
2. One set: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/document_update.py prepare --manifest loc/tmp/frame-set.json loc/PRD.md CLAUDE.md`. Edit only its `after` copies: replace a section's template comment or placeholder under its heading; a missing heading comes from `${CLAUDE_PLUGIN_ROOT}/templates/loc/PRD.md` (before `## Directions`) or `templates/CLAUDE.md`; the test command goes into `## Commands` (``- Tests: `<command>` ``, drafted so).
3. `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/document_update.py apply --manifest loc/tmp/frame-set.json --accepted loc/tmp/frame-drafts.md`: both or neither, and no line the drafts do not hold (no such file: without `--accepted`, nothing to write). `ok: false`: follow `recover` or `problems`; still so: report it whole and stop.
4. The patterns, as `patterns.md` says.
5. After a review: run the project's tests (`Commands`: some pin PRD sentences), fix what the new wording breaks, then add `PRD review: done <date>` to `loc/state/prd-review.md`, also when nothing had to change.
6. An old format: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/migrate.py`; its `failed` goes into the report. Then `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame.py`.
7. Delete the drafts file.
