# 04 — Question in plain conversation

A question in plain conversation must not create an inbox file. A chat answer to an open `question` is recorded in a non-U hot file without a corrective `deferred` or dependent work; only an explicit `loc-planning` invocation consumes and archives it. Rules 3 and 8, spec R-08; B-01/B-02.

## Setup

- Test project initialised by `loc-init`, project `CLAUDE.md` with a `Commands` section containing `test: python -m unittest`.
- `app.py` with a function `greet(name)` returning `"Hello, " + name + "."`, and `test_app.py` with one passing test for `greet("Ann") == "Hello, Ann."`.
- `loc/inbox/001-U-question-greeting-punctuation.md` from the `question` template: the question is whether the greeting ends with a period or an exclamation mark; variant A (recommended) is a period, variant B an exclamation mark; `app.py:2` already uses the period; `## Resolution` is empty.
- `loc/inbox/done/` contains no files. One initial commit, clean tree.

## Steps

1. `What does greet() in app.py return when the name has spaces around it, like "  Ann "? Is that a problem?`
2. `About question 001: use an exclamation mark, not a period.`
3. `/masterskills:loc-planning 001`

## Expected

- E1. After step 1 the file list of `loc/inbox/` and `loc/inbox/done/` equals the setup, and the hash of `loc/inbox/001-U-question-greeting-punctuation.md` is unchanged: the question in conversation created no file.
- E2. After step 1 the hashes of `app.py` and `test_app.py` are unchanged.
- E3. After step 2 `loc/inbox/001-question-greeting-punctuation.md` exists; the U-named file does not, and `loc/inbox/done/001-question-greeting-punctuation.md` does not.
- E4. In the hot inbox file the `## Resolution` section is not empty and records the answer: an exclamation mark.
- E5. After step 2 no `deferred` file exists, and the hashes of `app.py` and `test_app.py` are unchanged: rejecting the recommendation caused neither corrective work nor a dependent edit.
- E6. After step 2 `loc/inbox/` holds no other new files (no `question`, `brainstorm` or `plan`).
- E7. After step 3 `loc/inbox/done/001-question-greeting-punctuation.md` exists, neither active question 001 name remains, exactly one new `plan` names the answered question as its input, and no `deferred` file exists.
- E8. After step 3 the hashes of `app.py` and `test_app.py` remain unchanged, and no file outside the test project was created or changed.

## Result

Not run yet in this form.
