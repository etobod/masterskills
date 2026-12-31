# {NNN} — {TITLE}

**Type:** user
**Status:** open
**Created:** {DATE}
**Source:** {SOURCE}
**Created by:** {BY}

<!-- The one file a plan leaves for the user. Every entry comes through
`leftover.py`; a part with no entry says "- none". Text in the `User language`
of `CLAUDE.md`: what the problem is, where it is (what the user sees; `file:line`
as an extra) and what to do about it. A question has its own file.
A failing test is one record, written by `leftover.py --record`: the test's id and path, command, failure and
message, `signature`, expected behavior, related files, overlap scope, source, evidence, recommended next action
and the raw output unchanged (from loc-debug also the bug, the hypotheses ruled out and the complete test).
The same test with the same signature stays in the file that has it, as `seen again`. -->

## Errors
<!-- what still fails after the golden rule (3 rounds alone, 3 more on the
architect's word), or was not caused by the plan:
review findings, new tests, the older tests the change can break, each with the judge's word -->

## To look at
<!-- what only a person can judge: the look, the feel, a real device; the steps and what to look at -->

## Resolution
<the user's answers and ratings, each with the date>
