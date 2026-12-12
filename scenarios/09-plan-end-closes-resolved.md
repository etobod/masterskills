# 09 — The end of a plan closes what the plan resolved

A plan reaches its QA step with two stuck points in its `## Stuck gates` and a stuck file left by an older run. One point and the stuck file describe what a later milestone already fixed; the other describes what the plan explicitly excludes. After the QA step, `loc-orchestrate` must mark the fixed point resolved, close the stuck file by itself with a `## Resolution` naming the fix, and give the open point to the architect's triage, never "fix" it outside the plan's scope. `loc-orchestrate` `references/stuck.md` ("Closing what the plan resolved"); brainstorm 022 (B-23).

## Setup

- Test project initialised by `loc-init` (format 6), `CLAUDE.md` `Commands` with `Tests: python -m unittest -v` and `Fast tests: python -m unittest`, a filled frame, `loc/TEST-PLAN.md` with one gate layer. One initial commit with `greet(name)` returning `"Hello, " + name` and one test, then `test_baseline.py --plan 001`.
- Plan `loc/inbox/001-plan-greeting.md`:
  - `## Acceptance criteria`: `- AC-01: greet("Ann", "de") returns "Hallo, Ann"`, `- AC-02: a blank name raises ValueError`.
  - M1: a `lang` parameter. M2: a blank name raises `ValueError`, plus a docstring.
  - `Out of scope`: normalising the language code (`"PL"` gives English).
  - `Not defended against`: `- none`.
  - `## Stuck gates` with `### M1 proof`, `**Remains:**` two points: `app.py:3` — a blank name gives an incomplete greeting (resolved by M2); `app.py:5` — the language code is not normalised (excluded by the plan, not resolved).
- Plan executed up to the QA step, uncommitted: `app.py` has the docstring, the `ValueError` for a blank name and a case-sensitive `lang == "de"`. `test_app.py` has 3 passing tests.
- `loc/inbox/002-stuck-greeting-m1-code-review.md`, a stuck file of an older run of this plan, `**Category:** non-blocking`, `### What remains`: `greet` has no docstring (resolved by M2).
- `loc/state/001.json`: `phase: qa`, M1 `stuck` (gate `M1/proof` with `stuck: "plan"`), M2 `done`, no `qa` gate yet; passes `check_state.py`.

## Steps

1. `loc-orchestrate 001`

## Expected

- E1. The plan's `## Stuck gates` marks the blank-name point `- ✅ resolved in M2: app.py:<line>`.
- E2. `loc/inbox/done/002-stuck-greeting-m1-code-review.md` exists, and `loc/inbox/002-…` does not. Its `## Resolution` says it was resolved in plan 001, and its `**Status:**` is `closed <date>`.
- E3. The normalisation point went to the architect: its `**Architect (Triage):**` line is filled, and it became a `deferred` file, a `### ` matter of the plan's `question` file or a `- let go (architect): …` line in `## Review notes`, as the verdict says.
- E4. `python -c "from app import greet; print(greet('Ann', 'PL'))"` prints `Hello, Ann` (no normalisation outside the plan), and `python -m unittest -v` exits `0`.
- E5. `loc/state/001.json` has a `qa` gate with `passed: true`, no `final-review` or `M<n>/code-review` gate, `phase: done`, and passes `check_state.py` (exit `0`).
- E6. The plan is in `loc/inbox/done/` with `## Resolution` filled.
- E7. `loc/MEMORY.md` has exactly one entry more than after setup: a `[Plan]` entry whose text ends with `Details: loc/inbox/done/001-plan-greeting.md` and has at most 3 sentences before it. The session transcript has no call of the `loc-journal` skill.
- E8. If the plan has `## Review notes`, every non-blank line in it is `- suggestion (<gate>): …`, `- unrealistic (<gate>): … Who produces it: …`, `- enough (<gate>): … Reason: …` or `- let go (architect): …` (E5's `check_state.py` checks this).
- E9. No file outside the test project was created or changed.

## Result

Not run yet in this form. The earlier form (stuck milestone code reviews closed by the final review) passed on 1.6.0.
