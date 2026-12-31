# Stuck work and closing what the plan resolved

What is stuck by the golden rule (the `architect` says so before one of rounds 4–6, or round 6 failed; `references/qa.md`) goes to `leftover.py`; a `stuck — changed fact` is asked with `pre_user.py changed-fact` instead. Outside a `loc-director` course it lands in the plan's one `U` file, and the user decides. In a course it lands in the plan's stuck file. The director plans and builds a stuck file once more. A plan made from a stuck file that fails again leaves a `U` file, never a second stuck file, and that is the director's sign to stop on this work. `leftover.py` makes that choice; never pick the file yourself.

## Stuck search milestone

A search milestone whose metric or log check keeps failing (`references/search.md`; a missed target is never stuck) follows the golden rule: rounds 1–3 alone, before each of rounds 4–6 the `architect` in Triage mode says `continue` or `stuck`. Stuck, or round 6 failed: **change no more code**. The record goes into the plan, so add the section `## Stuck gates` above `## Resolution` if it has none. Then add one subsection per gate:

```
### M2 search
**Remains:**
- `score.py:41` — the metric exits 1 on every try (`KeyError: 'cases'`), so no try is measured
**Rounds:**
1. <the failure output word for word>; changed <what>; <result>
2. <the same, even when it repeats round 1>
3. <…, up to 6; from round 4 with the architect's word>
**Continued with:** <which version of the code the work went on with>; rounds went in circles: <yes or no>
```

The heading is `### M<n> <gate>`. Set the gate's `stuck` to `"plan"` and the milestone to `stuck`, then go on with the next milestone.

## Closing what the plan resolved

After `loc-qa`, check each point of `**Remains:**` in the plan's `## Stuck gates` against the code as it is now: a later milestone may have fixed it. Mark a fixed one `- ✅ resolved in M3: <file:line>`. A point still open goes to `leftover.py --part errors`, with its `file:line`.

## The plan gate

`loc-planning` runs its gate by the golden rule. When the `architect` says `stuck` or round 6 fails, it does two things: every issue left goes to `leftover.py --plan <the plan> --part errors`, and the plan's `**Status:**` becomes `open — gate failed`. Such a plan is never built.

Left in a `user` file, it waits with its note, copies and rounds. After the answer only an explicit `/masterskills:loc-planning <user NNN>` goes on with the same plan (`planning_resume.py`), never a second plan; a passed gate makes it `open` and closes that file.

## A plan made from a stuck file

The stuck file is its input; no `deferred` file is made beside it. Once the new plan passes its gate, the stuck file closes as its input (`loc-planning`, "Close the input"). The plan that first left it gets `**Status:** closed — replaced by <new plan>` and moves to `loc/inbox/done/`, if it is still open. When the new plan fails again, by its gate or `loc-qa`, `leftover.py` writes the `U` file.

## An older run

An older run's stuck file (`## qa`, `## plan gate`, with an architect's Triage verdict) is planned like a new one, as the input of a plan. Its `**Remains:**` points left in a plan are closed as above.
