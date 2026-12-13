# Test plan

The project's test contract, about one page. `loc-qa` keeps it in a plan's QA step
(the layers, section (b) and the parts map), never on the side. No history of rounds
and no requirement coverage.

## (a) Layers and commands

<!-- One line per layer: name, command, gate or report, when it runs. Layers run in `loc-qa`,
never after each milestone: a milestone runs only its own proof.
A "gate" layer must pass for the plan to be approved; a "report" only informs.
Mark layers that run only in CI as "CI only": they are not part of the verdict.
Example:
| Layer | Command | Kind | When |
|---|---|---|---|
| unit | `python -m pytest tests/unit -q` | gate | full, in `loc-qa` |
| integration | `python -m pytest tests/integration -q` | gate | full, in `loc-qa` |
| model behaviour | `python evals/run.py` | report | on demand |
| ui | `ui_check.py --url <page> --widths <widths> --check` and `--tokens <file> --files <changed>` (only this one with `Screenshots: declined`), from `## Frontend` in `CLAUDE.md` | gate | full, in `loc-qa`; a UI milestone's proof runs it on its pages |
| screenshots | `ui_check.py --url <page> --widths <widths> --out loc/tmp/design/shots`, from `## Frontend`; none with `Screenshots: declined` | gate | full, in `loc-qa` |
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
- marker of a known defect (e.g. `@pytest.mark.xfail(strict=True, reason="loc/inbox/NNN-…")`);
- directory of recorded data.
-->

## (f) Parts map

<!-- Which test file covers which part of the product, so no part is tested twice.
A part is a top-level module (`app.py`, `src/billing/`) or a step of a `loc/PRD.md` scenario,
named at its first entry. Each part has one test file: a later plan that touches the part
extends that file, never adds a second. An `e2e: scenario <n>` row is the one flow test of a
PRD scenario, written once the scenario works (each of its steps has a passing mapped part
test); it checks only the flow across parts. `Left to`: the project `qa-*` skills whose
`qa-paths:` match the part; its test leaves out what they check (`CLAUDE.md` `## Tests`).
`Unmapped:` lists the suite's test files no row names yet (`none` when all are mapped).
Example:
| Part | Test file | Scenarios | Left to |
|---|---|---|---|
| `app.py` greeting | `tests/test_app.py` | 1, 2 | — |
| `api/` endpoints | `tests/test_api.py` | 2 | `qa-api` |
| e2e: scenario 1 | `tests/e2e/test_greet_flow.py` | 1 | — |
-->

| Part | Test file | Scenarios | Left to |
|---|---|---|---|

Unmapped: none yet (no test suite)
