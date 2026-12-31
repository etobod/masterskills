# {NNN} — {TITLE}

**Type:** plan
**Status:** open
**Created:** {DATE}
**Source:** {SOURCE}
**Created by:** {BY}

## User's section
<!-- The user's scratchpad, for a human. Nothing goes from it to the decisions, criteria, plan, review findings or code. A model writes here only when the user names this section ("in my section"), then for a human: in the user's language, a picture first, then short numbered points; a pasted text word for word. It changes nothing the user wrote here unless asked. -->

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

## Review traceability
<only for a plan made from a `review`: QA reads the accepted findings from here, and no other review. `### loc/inbox/<the review's file>`, then one line per finding of it: `- 003 #1: fix → AC-01`, `- 003 #2: enough — <the judge's reason>`, `- 003 #3: question — <the answered question file>` or `- 003 #4: out of scope — <why>`>

## Risks and decisions
- <a risk or a decision, referring to B-xx or a `question` file>

## Plan gate
<record of the gate rounds: round, `check_plan.py` result, rubber-duck notes and what was fixed; at most 6 rounds, 3 alone and 3 with the architect>

## Resolution
<empty until handled: result of execution, date, commit>
