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
<!-- A milestone holds no check (no proof, test or review): the QA step checks the whole plan once, at its end, against ## Acceptance criteria. -->
<!-- A search milestone (a number to improve, missing the target accepted): `**Kind:** search` and its fields, see skills/loc-orchestrate/references/search.md. -->
<!-- Optional, only for what no command can see (look, feel, a real device): `**Manual check:** <steps and what the user looks at>`, put in the To look at part of the plan's U file at its end. -->

## Risks and decisions
- <a risk or a decision, referring to B-xx or a `question` file>

## Plan gate
<record of the gate rounds: round, `check_plan.py` result, rubber-duck notes and what was fixed; at most 3 rounds>

## Resolution
<empty until handled: result of execution, date, commit>
