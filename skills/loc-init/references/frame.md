# The project frame: one repair question

No goal, no work. Every plan and review is weighed against the **frame**: `loc/PRD.md` `## Goal`, `## Core idea` and `## Scenarios`; a test command and a `Fast tests:` line in `CLAUDE.md` `## Commands`; `CLAUDE.md` `## Invariants`, `## Limits` and `## User language`, which the judge, the architect and the critics weigh by; and `loc/` in the current format. A skill that needs it runs:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame.py
```

`ok: true` without `rework`: go on, read no further. Otherwise `missing` lists what is wrong, and `rework` the open plans written for an older format (`**Status:** needs rework (format 6)`), which no run takes until `loc-planning` reworks them. Do this in the main session, before anything else the skill does (no input read, no note, no state file, no course table, no agent): an agent cannot ask the user, and work on a broken frame is worthless.

## 1. Draft

Draft every missing part at once, in English, from what already exists, in this order:

1. the user's words in this conversation and the description given to `loc-init`;
2. open and done brainstorms in `loc/inbox/` (`## Topic`, `## Decisions`, `## Notes`), plans and `loc/MEMORY.md`;
3. the code: `README`, the package manifest, the entry points, the tests.

- **Goal**: what the project is for and for whom, two to four sentences.
- **Core idea**: two to five points, each a priority with its reason (`**Data first.** …`), not a description of the code.
- **Scenarios**: three to seven numbered uses: who, what they do, what they expect to see.
- **Test command** and **Fast tests**: from the project files (`package.json` `scripts.test`, `pyproject.toml`, `Makefile`, an existing `tests/` folder); fast tests are the quick part (unit tests, no browser), or the whole command when it is quick. No tests at all: propose the language's built-in runner (`python -m unittest`, `node --test`) and `Fast tests: none yet`; the first plan's QA step sets the suite up.
- **Invariants**: correctness rules the code already keeps and a review must check, one per line, each with where it shows (a test's assertion, a validation, the README): `- A saved entry is never lost on a failed write (tests/test_store.py).`
- **Limits**: what is not allowed: stated by the user, the README or the code (no network calls, sensitive data, a licence).
- **User language**: the language the user writes in this conversation.

Never invent a fact the sources do not give. An `Invariants` or `Limits` section with no source is drafted as `- none`, which counts as filled; another part with no source is drafted as a question in the text (`Who uses it: <you tell me>`), not a guess.

## 2. Ask

Show the repair as numbered steps, each exactly what will change, with the drafted text in full:

```
1. Migrate loc/ from format 6 to 7 (loc-init: adds the parts map and what else format 7 needs).
2. loc/PRD.md ## Goal: "<draft>"
3. CLAUDE.md ## Invariants (new section): "<draft>"
```

Then the plans to rework, by number, each with its command (`012: /masterskills:loc-planning 012`); after a migration, those its report lists under `rework`. `ok: true` with only `rework`: show them in one line and go on; a skill about to run one of them stops there.

Then one blocking `AskUserQuestion`, in the user's language, its options naming the steps:

- **Repair now** (recommended): every step as shown, then the command the user asked for.
- **Correct in my words**: the user writes what is wrong; redraft and ask again, the same three options.
- **No, stop**: stop at once. Write nothing, start no agent and no course; tell the user the work cannot start without the frame and list `missing`.

This first fill of an empty part is the window question; core rule 9's `PRD:` `question` file is only for changing a part that is already filled.

## 3. Repair

1. An old format or missing structure first: `Skill(skill: "masterskills:loc-init", args: "for <skill>")`; it migrates `loc/`, adds missing files and `CLAUDE.md` headings, and comes back. A migration to format 7 whose `failed` lists only items the drafts fill stays at format 6 for now.
2. Write each draft: replace the section's template comment or placeholder, keep the heading; a missing `loc/PRD.md` heading goes in from `${CLAUDE_PLUGIN_ROOT}/templates/loc/PRD.md`, before `## Directions`, a missing `CLAUDE.md` one from `${CLAUDE_PLUGIN_ROOT}/templates/CLAUDE.md`. The test commands go as lines in `CLAUDE.md` `## Commands` (`- Tests: \`<command>\``, `- Fast tests: \`<command>\`` or `- Fast tests: none yet`).
3. Still an old format: run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/migrate.py` again; it now reaches the current format, or its `failed` names what is left (`references/format.md`).
4. Run `frame.py` again: it must print `ok: true`. Then go back to the step that asked for the frame and carry on with the user's command.

## From a description (`loc-init` with free text)

The user described the project once; nothing they wrote may be lost.

1. The structure first: `init_project.py` as usual.
2. The frame from the description: sections 1 to 3 above, in one question. In the same question show what else the description gives for `CLAUDE.md` (`Commands`, `Frontend`, `Limits`, `User language`), filled only where those sections are empty.
3. The rest is work: a new brainstorm (`sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type brainstorm --slug "<topic>" --title "<topic>" --source "loc-init description" --by loc-init`). `## Topic`: one paragraph. `## Notes`: the description edited, every fact, name, link and number kept, nothing that went into the frame repeated. `## Open`: each unclear point, with a recommendation when there is one. No decisions: the user has not made any yet.
4. Report in one line that the user can keep talking in that brainstorm or plan it with `/masterskills:loc-planning <NNN>`.
