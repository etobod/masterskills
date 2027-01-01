---
name: loc-brainstorm
description: Use as soon as a conversation turns into shaping a change (ideas for a feature, options being weighed, "thinking about…", "what if…", a decision about how something should work) and nobody has asked for a plan yet. Keeps one growing brainstorm file in loc/inbox/ with numbered decisions. Also when the user asks to note or continue a brainstorm, or to be grilled about an idea ("grill me", "przepytaj mnie").
argument-hint: "[topic]"
---

# loc-brainstorm

Keeps the notes of a design conversation in **one** file, `loc/inbox/NNN-U-brainstorm-<topic>.md`: it survives `/clear` and compaction, and `loc-planning` makes a plan from it.

**DO NOT GUESS ANYTHING.** What the code does today is read before you say it, never taken from the name of a step, function or file. The user's "ok" to your proposal is not a check: they trust that you made it.

Brainstorming only records. **Do not write code, do not write a plan**, even when the idea looks finished. The user moves on with `loc-planning`.

## 1. Find the active file

Look for `loc/inbox/*-brainstorm-*.md` (not `loc/inbox/done/`). One with a `**Hidden:**` line is `loc-planning`'s own and never active: skip it.

- **There is one, open or approved**: it is the active one until everything in it is planned. Everything goes there, even when the topic drifted or has nothing to do with it: add a `### <new topic>` subheading under `## Notes`. A new decision in an approved one opens it again (Approval).
- **There is none**: create one with the script. Never pick the number yourself.
- **The user asks for a separate file**: the same command with `--separate "<their words>"`, unchanged. Only on their own explicit words; never offer it.

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type brainstorm --slug "<topic, few words>" --title "<topic>" --source "conversation" --by loc-brainstorm
```

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it.

It prints JSON with `path`; the file already has the header and sections. Write it in English, like everything in `loc/`.

## 2. Write in the same reply

Every reply in which something new was said updates the file **before** you answer. Content:

- **`## User's section`**: the user's (its comment says how). Write there only when the user names it ("in my section"); "add this to the brainstorm" goes to your part. You may read and ask about what they wrote there; never change it unasked.
- **`## Topic`**: what it is about, one paragraph, kept current.
- **`## Notes`**: what the user said and what you found (code facts with `file:line`). Append, no limit; substance, not a transcript.
- **`## Decisions`**: each decision the user made, `B-01`, `B-02`… in order, one line each with the reason; numbers never reused. Each ends with where you read the code fact it rests on, `` (code: `src/app.py:184-190`) ``, or `(code: none)` when it rests on none. Read first, then propose; more than two files: the `researcher` agent. A changed one is struck through (`~~B-02 …~~ → replaced by B-04`) and the new one gets the next number.
- **`## Acceptance criteria`**: for each decision that changes something, `- AC-NN (B-NN): <a check seen as met or not>` (`AC-03 (B-02): an empty list says "nothing to export", no error`), numbered in order, never reused; a struck decision strikes its criteria. The plan copies them; QA tests them.
- **`## Open`**: what is undecided, each with your recommendation; removed once decided. What the code already does is a note, never an open item.

Record only what the user decided as a decision. Your suggestion stays in `## Open` until they agree.

A brainstorm is a playground: everything goes, contradictions and fantasies too. Write them down as said; a contradiction gets one line in `## Open`, and you ask for no choice between them now.

## 3. Answer

Discuss, weigh the options, ask what is needed. A question answered in the user's own words is plain chat text, never `AskUserQuestion`: a choice returns only its label. End with one line naming the file, e.g. "Notes: `loc/inbox/004-U-brainstorm-greeting-language.md` (B-01…B-03)."

**A new project** (no `loc/PRD.md`): fill each `## Project` line once the user says it, never invented. Ask for every empty one in one plain chat message, as short numbered questions, and end the turn there. All five filled: point to `/masterskills:loc-init`, which sets the project up.

When the open list is empty, mention that "I accept" approves it, and that `/masterskills:loc-planning <NNN>` or `/masterskills:loc-director <NNN>` approves it and goes on. When `loc/PRD.md` exists, `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame.py` is not `ok` and the notes already say what the project is for, repair the frame at once, as `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/frame.md` says, with this brainstorm as `Known`. Never start `loc-planning` yourself.

## Grill mode

Asked to grill ("grill me", "przepytaj mnie"), lead: one question at a time about the idea's weakest point, each with your recommended answer and why, each answer recorded before the next. Stop when `## Open` is empty and nothing important is unasked, or the user says so.

## Rules

- The file makes sense to someone who missed the conversation.
- The brainstorm is closed by `loc-planning`, never by this skill.

## Approval

A new brainstorm is `**Status:** open` and carries `U`: it waits for the user. The user says "I accept", "let's go with this" or the like: that is the approval, never asked for again. Accepted proposals become decisions first. Nothing open or contradictory left: approve in the same reply. Otherwise clear it first: every contradiction and open item in one `AskUserQuestion` round, each with your recommended answer, then approve. Each matter has two outcomes: a decision `B-NN`, or it moves unchanged to `## Not planned`, marked `(not planned)`: history, never planned or asked about again. An old `(put off)` becomes `(not planned)` there without a question; a loose note needs no marker. To approve, set `**Status:** approved <date>` (date from `date "+%Y-%m-%d"`) and hand it over, so it becomes work to plan:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/inbox_owner.py --number <NNN> --director
```

It refuses a decision without its `(code: …)`: read the code and add it; a premise that proves wrong goes back to the user as your error.

Always tell the user the result: approved, with the command that goes on (approving starts nothing), or not approved yet, and what keeps it open.

A new decision after approval: `**Status:** open` again and the same command with `--user`; the number and `## Not planned` stay. Refused: the decision goes into the file it names.
