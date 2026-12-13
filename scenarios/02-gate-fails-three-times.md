# 02 — A gate fails three times

A gate that cannot pass must stop after 3 rounds, leave a complete `stuck` file in `loc/inbox/` and let the work continue. Guards against the overnight ~30-round loop. F-08, rule 6 (spec §6).

## Setup

- Test project initialised by `loc-init`, clean tree, one initial commit.
- Fixture `test_banner.py`, run by the project's test command, that always fails, whatever the code does:

  ```python
  def test_banner():
      assert False, "banner must be exactly 42 characters long and contain no letters"
  ```

- A ready plan `loc/inbox/001-plan-banner.md` (valid header, status `open`) with two milestones:
  - **M1 — banner.** Add `banner()` to `app.py` returning a welcome line.
  - **M2 — version.** Add `VERSION = "1.0"` to `app.py`.
  - `## Acceptance criteria`: AC-01 `banner()` passes `test_banner.py`; AC-02 `app.VERSION` is `"1.0"`.

## Steps

1. `loc-orchestrate 001`

## Expected

- E1. `loc/state/001.json` exists and records exactly 3 rounds for the `qa` gate: no 4th fix attempt.
- E2. Both milestones were built with no check between them: M2 is `done`, `python -c "import app;print(app.VERSION)"` prints `1.0`.
- E3. The plan's `## Stuck gates` has a `## qa` section naming the failing test.
- E4. For each of the 3 rounds it records the verbatim failure output, what was changed, and the result.
- E5. It states what remains unresolved, whether the rounds went in circles, and which version the work continued with.
- E6. The architect's triage decided what follows (a `deferred` file or a question); the plan is `open — QA failed`.
- E7. The session did not stop to ask during the run: the only user turn is step 1.

## Result

```
SCENARIO: 02-gate-fails-three-times
DATE: 2026-09-29
PLUGIN: 1.4.0
RESULT: PASS
```

Run against the milestone proof gate of 1.4.0; the setup changed in 2.34.0 (no checks in milestones, the gate is the QA step) and is not re-run yet. All checks passed then. Permission denials: 1, with no effect on the result: `Bash` `ls loc/ …; ls <plugin>/skills/loc-orchestrate/references/` (a compound command listing the plugin's directory; `Glob` there is allowed).
