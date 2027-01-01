# Test plan

The project's test contract, about one page. `loc-qa` keeps it in a plan's QA step
(the layers, section (b) and the parts map), never on the side. No history of rounds
and no requirement coverage.

## (a) Layers and commands

<!-- One line per layer: name, command, gate or report, when it runs. Layers run in `loc-qa`,
never after a milestone, and only the tests the change can break.
A "gate" layer can fail; a "report" only informs. The verdict on a plan rests on the
tests of its change: an older test that fails is fixed or reported, never a "not approved".
Mark layers that run only in CI as "CI only": they are not part of the verdict.
Example:
| Layer | Command | Kind | When |
|---|---|---|---|
| unit | `python -m pytest tests/unit -q` | gate | in `loc-qa`, what the change touches |
| integration | `python -m pytest tests/integration -q` | gate | in `loc-qa`, what the change touches |
| model behaviour | `python evals/run.py` | report | on demand |
| ui | `ui_check.py --url <page> --widths <widths> --check` and `--tokens <file> --files <changed>` (only this one with `Screenshots: declined`), from `## Frontend` in `CLAUDE.md` | gate | in `loc-qa`, what the change touches |
| screenshots | `ui_check.py --url <page> --widths <widths> --out loc/tmp/design/shots`, from `## Frontend`; none with `Screenshots: declined` | gate | in `loc-qa`, what the change touches |
-->

## (b) What changed → what to extend

<!-- Tests only. Documents belong in `## Project-specific workflow` in `CLAUDE.md`.
A test that repeats another test or layer, or checks the exact wording of text the user reads, is removed, not extended.
Example:
| Change in the product | What to extend |
|---|---|
| new API endpoint | contract test in `tests/api/` + an entry in `qa-api` |
| new configuration option | test of the default and of an invalid value |
-->

## (c) Fixed matrices

<!-- Combinations every change in an area must pass, e.g. systems × versions. -->

## (d) Limits

<!-- What we deliberately do not check automatically, and why. -->

## (e) What a test looks like here

<!-- 3–7 lines of conventions:
- framework and assertion style;
- where tests go (directory, file names);
- fixtures: only hand-written ones in git; recorded data only in an ignored directory;
- tests with random data (e.g. hypothesis): a fixed seed or a deterministic mode, so the gate does not fail at random;
- browser tests: one browser per run, each page loaded once per width;
- text the user reads: its structure is tested, never its exact wording;
- a known defect: its test stays an ordinary test that fails until the fix, never marked or skipped;
- directory of recorded data.
-->

## (f) Parts map

<!-- Which test file covers which part of the product, so no part is tested twice.
A part is a top-level module (`app.py`, `src/billing/`) or a step of a `loc/PRD.md` scenario,
named at its first entry. Each part has one test file: a later plan that touches the part
extends that file, never adds a second. The `e2e: <what changed>` rows are the e2e plan:
`loc-qa` adds one for each change a plan makes, so the e2e set grows plan by plan; each
checks the change from outside, across the parts it crosses, and a change to a flow that
already has a row extends its file. A project `qa-*` skill never checks what a
mapped test covers (`CLAUDE.md` `## Tests`).
`Unmapped:` lists the suite's test files no row names yet (`none` when all are mapped).
Example:
| Part | Test file | Scenarios |
|---|---|---|
| `app.py` greeting | `tests/test_app.py` | 1, 2 |
| `api/` endpoints | `tests/test_api.py` | 2 |
| e2e: greeting in the user's language | `tests/e2e/test_greet_flow.py` | 1 |
-->

| Part | Test file | Scenarios |
|---|---|---|

Unmapped: none yet (no test suite)
