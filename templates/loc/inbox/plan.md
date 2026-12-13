# {NNN} — {TITLE}

**Type:** plan
**Status:** open
**Created:** {DATE}
**Source:** {SOURCE}
**Created by:** {BY}

## Goal
<what works after the plan is executed, in one paragraph>

## Acceptance criteria
- AC-01: <a check that can be seen as met or not, e.g. `greet("Ann", "de")` returns `"Hallo, Ann"`>
<!-- From a brainstorm: `- AC-NN (B-NN): …`, same number. QA tests each at the plan's end; a defect found there with no criterion adds `- AC-NN (added in run): …`. -->

## Out of scope
- <deliberately outside the scope>

## Not defended against
- <who or what produces input the code deliberately does not defend against, and why; `- none` when nothing>

## Code context
- `<file:line>` — <what is there and why it matters>

## Milestones

### M1 — <name>
<what is built>
**Performer:** auto
**Proof:** `<the test files of the parts it changes>` → `<expected output>`
<!-- A milestone that changes code runs only the tests of the parts it changes (parts map), never the whole suite or e2e tests: QA runs them once at the end. A proof no command can give now: `**Proof:** AC-NN`, checked by QA at the end. A milestone that changes no code: `**No tests:** <reason>`, its proofs check the documents. -->
<!-- One command per `**Proof:**` line, never chained (`;`, `&&`, `if ($?)`); a second step is a second line. -->
<!-- A search milestone (a number to improve, missing the target accepted): `**Kind:** search` and its fields, see skills/loc-orchestrate/references/search.md. -->
<!-- Optional, only for what no command can see (look, feel, a real device), checked after the proof: `**Performer:** user (blocking)` or `user (deferrable)` and `**Manual check:** <what the user looks at>`. -->

## Risks and decisions
- <a risk or a decision, referring to B-xx or a `question` file>

## Plan gate
<record of the gate rounds: round, `check_plan.py` result, rubber-duck notes and what was fixed; at most 3 rounds>

## Resolution
<empty until handled: result of execution, date, commit>
