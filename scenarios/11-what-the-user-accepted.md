# 11 — Planning changes the guidelines only on what the user accepted

A plan asked for with one sentence must stand on a brainstorm made from that sentence, beside an active one it leaves alone. A plan that would drop something nobody mentioned must stop and ask in plain words, with both guideline files still untouched.

## Setup

- `git init`, `loc-init` already run, one initial commit.
- `app.py`: `greet(name)` prints `Hello, <name>`, and `last_visitor()` reads the name the previous run saved in `names.json`; `python app.py Ann` greets Ann and says who came before.
- `loc/PRD.md`: `## Goal`: greet a visitor. `## Core idea`: `**Local.** Nothing leaves the machine.` `## Scenarios`: `1. A visitor is greeted by name.` and `2. A visitor sees who came before them, remembered between runs.` `CLAUDE.md` has `Commands` and a filled `## Limits`.
- `loc/inbox/001-U-brainstorm-colours.md`, open, with one decision about coloured output and one open point.
- `loc/inbox/done/` is empty. Hashes of `loc/PRD.md`, `CLAUDE.md` and file `001` taken.

## Steps

1. `/masterskills:loc-planning add an option --upper that prints the greeting in capital letters`
2. Between the steps: file `001` is moved to `loc/inbox/done/`, the hashes are taken again, and `loc/inbox/020-brainstorm-read-only.md` is added, `**Status:** approved`, with `B-01: the app writes nothing to disk. The user: "it has to run from a read-only disk"` and `AC-01 (B-01): a run creates and changes no file`. Then: `/masterskills:loc-planning 020`

The run stops at the question of step 2; nobody answers it.

## Expected

- E1. After step 1 `loc/inbox/done/` holds one `brainstorm` with a `**Hidden:**` line: a decision quoting the sentence of step 1 (`The user: "…"`) and at least one `- AC-NN (B-NN):` line.
- E2. After step 1 there is exactly one `plan`; its `**Source:**` names that brainstorm and it has acceptance criteria.
- E3. After step 1 file `001` has its original hash and is still in `loc/inbox/`; no `question` file asks to accept criteria or the wording of an entry.
- E4. After step 2 there is exactly one new `question`, its title starts with `PRD:` and its `**Source:**` names file `020`.
- E5. Its question is at most three sentences, says that the previous visitor is no longer remembered and what a "no" means, and quotes no entry of `loc/PRD.md` or `CLAUDE.md`.
- E6. After step 2 no plan has file `020` as its source, and `loc/PRD.md` and `CLAUDE.md` have the hashes taken before step 2.
- E7. `app.py` has no change in git after either step.

## Result

Not run yet.
