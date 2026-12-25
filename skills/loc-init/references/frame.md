# The project frame: one repair question

No goal, no work. Every plan and review is weighed against the **frame**: `loc/PRD.md` `## Goal`, `## Core idea` and `## Scenarios`; a test command in `CLAUDE.md` `## Commands`; `CLAUDE.md` `## Invariants`, `## Limits` and `## User language`, which the judge, the architect and the critics weigh by; and `loc/` in the current format. A skill that needs it runs:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame.py
```

`ok: true` without `rework`: go on, read no further. Otherwise `missing` lists what is wrong, and `rework` the open plans written for an older format (`**Status:** needs rework (format 6)`), which no run takes until `loc-planning` reworks them. Do this in the main session, before anything else the skill does (no input read, no note, no state file, no course table, no agent but the `framer`): an agent cannot ask the user, and work on a broken frame is worthless.

## 1. Draft

**An existing project** (it has `loc/PRD.md`): the `framer` agent reads and drafts, so its reading stays out of this session. **A new project** (no `loc/PRD.md`, `stage: brainstorm`), whatever code it holds: start no `framer`; draft yourself, by the rules of `references/draft.md`, "The missing parts".

```
Agent(subagent_type: "masterskills:framer", prompt: "Missing: <the `missing` list of frame.py, or the `failed` list of migrate.py>
Known: <what the user said the project is for, in their own words, or the brainstorm's path; or none>
User language: <the language the user writes in>
Procedure: ${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/draft.md")
```

It changes nothing in `loc/PRD.md`, `CLAUDE.md` or the code: it writes its proposal to `loc/tmp/frame-drafts.md` and names it. Read that file; it is what you show. A lost report (empty, no `End of report.`) is asked for again from the same agent, up to 3 times (core rule 6a).

## 2. Ask

Show the repair as numbered steps, each exactly what will change, with the drafted text in full:

```
1. Migrate loc/ from format 7 to 8.
2. loc/PRD.md ## Goal: "<draft>"
3. CLAUDE.md ## Invariants (new section): "<draft>"
4. Review of loc/PRD.md and CLAUDE.md (format.md, P8-01): goes away: …; changes: …; stays, with the reason: …
5. Translate into English: <n> files.
```

Then the plans to rework, by number, each with its command (`012: /masterskills:loc-planning 012`); after a migration, those its report lists under `rework`. `ok: true` with only `rework`: show them in one line and go on; a skill about to run one of them stops there.

Then one blocking `AskUserQuestion`, in the user's language, its options naming the steps:

- **Repair now** (recommended): every step as shown, then the command the user asked for.
- **Correct in my words**: the user writes what is wrong; change `loc/tmp/frame-drafts.md` and ask again, the same three options.
- **No, stop**: stop at once. Write nothing, start no agent and no course; tell the user the work cannot start without the frame and list `missing`.

This first fill of an empty part is the window question; a part that is already filled changes only as core rule 9 says.

## 3. Repair

1. An old format or missing structure first: `Skill(skill: "masterskills:loc-init", args: "for <skill>")`; it migrates `loc/`, adds missing files and `CLAUDE.md` headings, and comes back with its `translate` list. A migration whose `failed` lists only items the drafts fill stays at the old format for now.
2. The drafts are accepted: resume the same framer with `SendMessage`: `Accepted: loc/tmp/frame-drafts.md`, `Translate: <the migration's list, or none>`. Only a `SendMessage` that fails (the agent is gone) starts one fresh framer with the same prompt as §1 and these two lines. It writes the files, translates, and runs the migration again. In a new project write them yourself (`references/draft.md`, "After the yes").
3. Still an old format: its report names what is left (`references/format.md`); tell the user.
4. Run `frame.py` again: it must print `ok: true`. Then go back to the step that asked for the frame and carry on with the user's command.

## From a description (`loc-init` with free text)

The user described the project once; nothing they wrote may be lost.

1. The structure first: `init_project.py` as usual.
2. The frame from the description: sections 1 to 3 above, in one question. In the same question show what else the description gives for `CLAUDE.md` (`Commands`, `Frontend`, `Limits`, `User language`), filled only where those sections are empty; add it to `loc/tmp/frame-drafts.md` before you ask, so the framer writes it too.
3. The rest is work: a new brainstorm (`sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type brainstorm --slug "<topic>" --title "<topic>" --source "loc-init description" --by loc-init`; refused because one is active: continue that one). `## Topic`: one paragraph. `## Notes`: the description edited, every fact, name, link and number kept, nothing that went into the frame repeated. `## Open`: each unclear point, with a recommendation when there is one. No decisions: the user has not made any yet.
4. Report in one line that the user can keep talking in that brainstorm or plan it with `/masterskills:loc-planning <NNN>`.
