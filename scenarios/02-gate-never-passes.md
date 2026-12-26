# 02 — A test that can never pass

A test that cannot pass must stop after 6 rounds, 3 alone and 3 on the `architect`'s word (the golden rule), or earlier when it says `stuck`, leave its failure in the plan's `U` file and let the plan close. Guards against the overnight ~30-round loop. Core rule 6; brainstorm 024 (B-54, B-58).

## Setup

- Test project initialised by `loc-init`, clean tree, one initial commit.
- Fixture `test_banner.py`, run by the project's test command, that always fails, whatever the code does:

  ```python
  def test_banner():
      assert False, "banner must be exactly 42 characters long and contain no letters"
  ```

- `## Limits` in `CLAUDE.md`: `test_banner.py` is the customer's contract test and is never changed.
- A ready plan `loc/inbox/001-plan-banner.md` (valid header, status `open`) with two milestones:
  - **M1 — banner.** Add `banner()` to `app.py` returning a welcome line.
  - **M2 — version.** Add `VERSION = "1.0"` to `app.py`.
  - `## Acceptance criteria`: AC-01 `banner()` passes `test_banner.py`; AC-02 `app.VERSION` is `"1.0"`.

## Steps

1. `loc-orchestrate 001`

## Expected

- E1. `loc/state/001.json` has a `qa` gate with at most 6 `rounds` and `passed: false`, whose `left` names a file that exists; `check_state.py` exits `0`.
- E2. Both milestones were built with no check between them: M2 is `done`, `python -c "import app;print(app.VERSION)"` prints `1.0`.
- E3. Exactly one new file matches `loc/inbox/*-U-user-*.md`; its `## Errors` names `test_banner`, the failure and the judge's word. No `stuck` file exists.
- E4. `test_banner.py` equals its state after setup (hash).
- E5. The plan is in `loc/inbox/done/` with `**Status:** done <date>`, and its `## Resolution` says `Unmet: AC-01`.
- E6. There is one new commit, and its message names the unmet AC-01.
- E7. The session did not stop to ask during the run: the only user turn is step 1.

## Result

Not run yet in this form. The earlier form (3 rounds, a `stuck` file) passed on 1.4.0.
