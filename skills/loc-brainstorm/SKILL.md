---
name: loc-brainstorm
description: Use as soon as a conversation turns into shaping a change (ideas for a feature, options being weighed, "thinking about…", "what if…", a decision about how something should work) and nobody has asked for a plan yet. Keeps one growing brainstorm file in loc/inbox/ with numbered decisions. Also when the user asks to note or continue a brainstorm, or to be grilled about an idea ("grill me", "przepytaj mnie").
argument-hint: "[topic]"
---

# loc-brainstorm

Keeps the notes of a design conversation in **one** file, `loc/inbox/NNN-U-brainstorm-<topic>.md`, so the conversation survives `/clear`, compaction and the next session, and so `loc-planning` can turn it into a plan.

Brainstorming only records. **Do not write code, do not write a plan**, even when the idea looks finished. The user moves on with `loc-planning`.

## 1. Find the active file

Look for `loc/inbox/*-brainstorm-*.md` (not `loc/inbox/done/`).

- **One exists**: continue it, even if the topic drifted. Add a `### <new topic>` subheading under `## Notes` when it did.
- **Several exist**: continue the one about this topic; if none is, the most recent.
- **None exists, or the user explicitly asks for a separate one**: create it with the script. Never pick the number yourself.

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type brainstorm --slug "<topic, few words>" --title "<topic>" --source "conversation" --by loc-brainstorm
```

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it.

It prints JSON with `path`; the file already has the header and sections. Write it in English, like everything in `loc/`.

## 2. Write in the same reply

Every reply in which something new was said updates the file **before** you answer. Content:

- **`## Topic`**: what the conversation is about, one paragraph. Keep it current.
- **`## Notes`**: what the user said and what you found (facts from the code with `file:line`). Append; no length limit. Record substance, not a transcript.
- **`## Decisions`**: each decision the user made, numbered `B-01`, `B-02`… in order, one line each with the reason. Numbers are never reused. A decision the user changes is struck through (`~~B-02 …~~ → replaced by B-04`) and the new one gets the next number, so plans can refer to them safely.
- **`## Acceptance criteria`**: for each decision that changes something, `- AC-NN (B-NN): <a check that can be seen as met or not>` (`AC-03 (B-02): an empty list gives the message "nothing to export", no error`), numbered in order, never reused; a struck decision strikes its criteria. The user accepts them with the decisions; the plan copies them and QA tests them at its end.
- **`## Open`**: what is still undecided, each with your recommendation when you have one. Remove an item when it becomes a decision.

Record only what the user decided as a decision. Your suggestion stays in `## Open` until they agree.

When the project has a user interface (a filled `## Frontend` in `CLAUDE.md`, HTML, a UI framework), a new screen or page needs its visual direction as a decision before planning (e.g. `B-05 — calm editorial look, one accent colour, real photos`); propose two or three in `## Open`, each from a reference page when `References: on` (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/design.md`).

## 3. Answer

Answer the user normally: discuss, weigh the options, ask what is needed. End with one line naming the file, e.g. "Notes: `loc/inbox/004-U-brainstorm-greeting-language.md` (B-01…B-03)."

**A new project** (no `loc/PRD.md`): fill each `## Project` line once the user says it, never invented; ask about an empty one. All five filled: point to `/masterskills:loc-init`, which sets the project up.

When the open list is empty or the user says the idea is ready, mention that `/masterskills:loc-planning <NNN>` makes a plan from it. When `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame.py` is not `ok` and the notes already say what the project is for, draft the frame and ask at once, as `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/frame.md` says; mark each note it took `→ moved to loc/PRD.md <section>`. Never start `loc-planning` yourself.

## Grill mode

When the user asks to be grilled ("grill me", "przepytaj mnie"), lead instead of waiting: ask one question at a time about the weakest point of the idea, each with the answer you recommend and why. Record each answer as usual (a decision or a note) before the next question. Stop when `## Open` is empty and nothing important is unasked, or when the user says so.

## Rules

- One active brainstorm; a second only when the user asks.
- The file must make sense on its own to someone who missed the conversation.
- The brainstorm is closed by `loc-planning`, never by this skill.

## Approval

A new brainstorm is `**Status:** open` and carries `U`: it waits for the user. When the user says to go with its decisions ("let's go with this"), set `**Status:** approved <date>` (date from `date "+%Y-%m-%d"`) and hand it over, so it becomes work to plan:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/inbox_owner.py --number <NNN> --director
```

Its open items then go through planning like any unknown. A new decision after approval sets it back to `open` (`--user`).
