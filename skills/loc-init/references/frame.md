# The project frame: repaired at once

No goal, no work. Every plan and review is weighed against the **frame**: `loc/PRD.md` `## Goal`, `## Core idea` and `## Scenarios`; a test command in `CLAUDE.md` `## Commands`; `CLAUDE.md` `## Invariants`, `## Limits` and `## User language`, which the judge, the architect and the critics weigh by; and `loc/` in the current format. A skill that needs it runs:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame.py
```

`ok: true` without `rework`: go on, read no further. Otherwise `missing` lists what is wrong, and `rework` the open plans written for an older format (`**Status:** needs rework (format 6)`), which no run takes until `loc-planning` reworks them. Do this in the main session, before anything else the skill does (no input read, no note, no state file, no course table, no agent but those named here): work on a broken frame is worthless. **Start without asking**: the `judge` stands for the user, who is asked only what §4 names.

## 1. Structure

An old format or missing structure: `Skill(skill: "masterskills:loc-init", args: "for <skill>")`; it migrates `loc/`, adds missing files and `CLAUDE.md` headings, and comes back with its `failed` and `translate` lists. A migration whose `failed` lists only items the drafts fill stays at the old format for now.

## 2. Draft and translate

**An existing project** (it has `loc/PRD.md`): the `framer` agent reads, translates and drafts, so its reading stays out of this session. **A new project** (no `loc/PRD.md`, `stage: brainstorm`), whatever code it holds: start no `framer`; go on as `loc-init`, "A new project".

```
Agent(subagent_type: "masterskills:framer", prompt: "Missing: <the `missing` list of frame.py, or the `failed` list of migrate.py; `patterns` to check `loc/PATTERNS.md`; or none>
Translate: <the migration's `translate` list, or none>
Known: <what the user said the project is for, in their own words, or the brainstorm's path; or none>
User language: <the language the user writes in>
Procedure: ${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/draft.md")
```

It translates the listed files at once: only their language changes. Its drafts go into `loc/tmp/frame-drafts.md`; nothing else in the project changes yet. `Missing: none`, or only `patterns` and no drafts: go to §5, step 3. Something missing but nothing to change (a clean review): §5, step 1, all the same, since it records the review.

A lost report (core rule 6a): `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/lost_report.py report --store loc/tmp/frame-lost.md --task framer --role framer --agent <its id> [--report <file>]`, then its `next_action`; never a second framer. `failed_round`: `Status: stopped: technical — <summary>` to the user, no inbox file; the `architect` and `judge` of §3 count there too.

## 3. Check

Both read `loc/tmp/frame-drafts.md`, `loc/PRD.md`, `CLAUDE.md` and, with `patterns`, `loc/PATTERNS.md`, given by path:

1. The `architect` agent, `Mode: entries`: are the drafts of `loc/PRD.md` and `CLAUDE.md` well written? None of them: skip it.
2. The `judge` agent, `Mode: entries`: does each follow from its source?

Their `fix`, `not allowed` and `missing` lines go to the framer as `Correct: <the lines>`: resume the same framer with `SendMessage`: that line. Only a `SendMessage` that fails (the agent is gone) starts one fresh framer with the same prompt as §2, `Translate: none` and that line added. Then both check again, by the golden rule (core rule 6; what is left goes to §4, not to `leftover.py`). `not allowed — ask the user` goes to §4 at once, no rounds.

## 4. Ask only what nobody can know

What is left goes through `pre_user.py` (core rule 3; `--store loc/tmp/frame-check.md`). Nothing stays the user's: go to §5. Otherwise one `AskUserQuestion`, in the user's language and plain words, one matter each, the recommended answer first:

- a part the frame needs that has no source (`<you tell me>`), or that the judge still refuses;
- a review change that alters what a filled `Goal`, `Core idea` or `Scenarios` point promises (core rule 9). History dropped or a renamed file is no such change.

Any other change still refused is dropped: the `Accepted:` message ends with `Dropped: <its numbers>`. The answers go to the framer as `Correct:` lines (§3), in the user's words, and the `judge` checks the drafts once more with those words as the basis. No answer to a part the frame needs: write the rest; the work that asked for the frame stops.

## 5. Write

1. The framer again, as in §3, with `Accepted: loc/tmp/frame-drafts.md` in place of `Correct:`. It writes both documents as one set (`document_update.py`) and runs the migration again. A set not applied: tell the user its `problems` and `recover`, and stop.
2. Pattern entries removed or corrected: tell the user which and why, and that the old text is in `loc/state/patterns-review.md`.
3. Run `frame.py` again. `ok: true`: tell the user in at most five lines what changed, and that the old lines are in `loc/state/prd-review.md` when a review replaced any; list the plans to rework with their command (`012: /masterskills:loc-planning 012`), end each brainstorm note used with `→ moved to <file> <section>`; then carry on with the user's command, unless it runs one of those plans. Not `ok`: name what is left (`references/format.md`) and stop.

## From a description (`loc-init` with free text)

The user described the project once; nothing they wrote may be lost.

1. The structure first: `init_project.py` as usual.
2. The frame from the description: sections 1 to 5 above, the description as `Known`. It also fills `Commands`, `Frontend`, `Limits` and `User language` of `CLAUDE.md` where they are empty: name those in `Missing`.
3. The rest is work: a new brainstorm (`sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type brainstorm --slug "<topic>" --title "<topic>" --source "loc-init description" --by loc-init`; refused because one is open: continue that one). `## Topic`: one paragraph. `## Notes`: the description edited, every fact, name, link and number kept, nothing that went into the frame repeated. `## Open`: each unclear point, with a recommendation when there is one. No decisions: the user has not made any yet.
4. Report in one line that the user can keep talking in that brainstorm or plan it with `/masterskills:loc-planning <NNN>`.
