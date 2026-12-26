**DO NOT GUESS ANYTHING.** Check it in the code or by running it, or say that it was not checked.

## Commands
<!-- Exact build, test, lint and run commands. Skills use these and never guess. -->
<!-- A milestone runs no tests; the plan's QA step runs, once, only the tests the change can break. -->

## Tests
<!-- How the plugin's tests relate to the project's own checks. -->
- A project `qa-*` skill never checks what the plugin's part and e2e tests (the parts map of `loc/TEST-PLAN.md`) already cover: two tests of one thing cost twice and drift apart.

## Invariants
<!-- Correctness rules that every review checks. -->

## Manual verification / UAT
<!-- How a person checks the result by hand. -->

## Developer notes
<!-- Project conventions the code does not state by itself. A `Generated:` line names files reviews skip, e.g. `Generated: api/client_gen.py, build/`. -->

## Limits
<!-- What is not allowed: e.g. no cloud services, sensitive data. -->

## User language
<!-- The language the user reads best, e.g. Polish. Question files are written in it; everything else in `loc/` is English. Empty: English. -->

## Diagrams
<!-- Topics whose diagram `loc-diagram` keeps in `loc/diagrams/` when the user asks for it again, one per line, e.g. "saving an entry". -->

## Frontend
<!-- Only for a project with a user interface; empty: none. The UI check command (masterskills scripts/ui_check.py, which fails on a defect and takes the screenshot), Screenshots: on or declined, References: on or off, the tokens file, the pages and the widths, e.g. 375, 768, 1440; Scene views: the project's own screenshot command for states an address cannot reach, or none; an optional design plugin and its review command. Plans prove UI milestones with them, loc-review runs the design review. -->

## Project-specific workflow
<!-- Deviations from the plugin's workflow, e.g. which documents a plan must update after a change. -->
