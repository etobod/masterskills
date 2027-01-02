# The state file `loc/state/<NNN>.json`

`<NNN>` is the plan's number. The file is the memory of the run: after `/clear`, compaction or a new session, the next step is read from it, never guessed or asked. Write it in English, with the Write or Edit tool (a script or heredoc asks for permission). Update it **before** each step starts and **after** each step ends. A hook checks it after every write (the plan's `## Review notes` included): when it reports problems, fix the file before the next step. Take the time from `date "+%Y-%m-%d %H:%M"`.

## Start value

One entry in `milestones` per `### ` heading under `## Milestones`, in order:

```json
{
  "plan": "loc/inbox/018-plan-csv-export.md",
  "mode": "agent",
  "started_by": "user",
  "milestone": 1,
  "phase": "start",
  "milestones": [
    {"id": "M1", "status": "pending", "start": null, "end": null},
    {"id": "M2", "status": "pending", "start": null, "end": null}
  ],
  "gates": {},
  "deviations": [],
  "next_action": "Take the start snapshot of M1, then implement M1: <one line>",
  "updated": "2026-01-15 14:30"
}
```

## Fields

- `mode`: `agent`, the `orchestrator` agent runs the plan. Older runs have `inline` or `subagent`.
- `started_by`: `user` or `director`, whoever started or resumed the run last. It decides what an answer does: the same run goes on by itself, or the director resumes it. Older runs have none.
- `questions` (optional): every question of the plan without an applied answer, `{"file": "loc/inbox/NNN-U-question-....md", "ask": "<one line>"}` (older: plan's U file). An entry leaves only when its answer is applied: its done path in the plan's `## Resolution` and appended to `next_action` (keeping its text), the file in `loc/inbox/done/`.
- `waits_for_plan` (optional, only in a course): the path of the plan, paused earlier, whose files the work left changes (`references/run.md` §4).
- `lost` (optional): the attempts at lost agent reports, written only by `lost_report.py`; a resume goes on from their `next_action`. A `failed` one needs a gate's `left`.
- `pre_user` (optional): matters checked before the user, written only by `pre_user.py`; none is half checked at `journal`.
- `documents` (optional): `{"answer": "<question file>", "files": ["loc/PRD.md"]}`, what an answered outdated decision changed (`references/run.md` §3).
- `milestone`, `phase`: where the run is. Phases in order: `start`, then per milestone `implement` (a search milestone: `search`), then `review`, `qa`, `journal`, `done`.
- `milestones[].status`: `pending`, `in_progress`, `done` (built), `stuck` (a gate gave up; the run went on) or `waiting` (for an answer or for `waits_for_plan`; `pending` again once it is there; none is left at `review`). `start` and `end` are snapshot hashes, written only by the snapshot script:

  ```sh
  sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/snapshot.py --state loc/state/<NNN>.json --milestone <n> --point start
  sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/snapshot.py --state loc/state/<NNN>.json --milestone <n> --point end
  ```

  `--point end` prints the milestone's `diff` command and changed `files`. Take a new `end` after every fix, so the diff always matches the tree.
- `gates`: one entry per gate that ran: `M<n>/search` (with `"log"`, `references/search.md`, at most 6 rounds, `"stuck": "plan"` once the architect says `stuck` or round 6 fails), `review` and `qa` (`references/qa.md`); an older run may hold `M<n>/proof`, `M<n>/design` or a `qa` with `stuck` and `triage`. Each is `{"rounds": <n>, "passed": <bool>}`. `review` runs once and keeps `"verdicts": {"confirmed": 2, "needs_validation": 1, "rejected": 0}` (`references/gates.md`) and `"findings"`, the path of the findings file. Increase `rounds` **before** running the check of that round, so an interrupted round still counts. `qa` follows the golden rule: at most 6 rounds; what is left names the file `leftover.py` wrote in `"left"`. `qa` takes `loc-qa`'s report: its rounds, `passed` on APPROVED, its `left`. The script rejects a seventh round, and a `journal` or `done` phase without a finished `review`, `loc-qa`'s verdict or an outcome for every finding, or with a question left. A run of 2.38 or older fixed within the review, up to 6 rounds, with `"review_from"` and no findings file. Passed or `left`: it goes on with `loc-qa`. Cut in between: write its unfixed findings into the findings file as `open`, set `findings` and `passed: true`, then `loc-qa`. Passed in round 1: write `None.` A run of an older format (gates `M<n>/red`, `M<n>/code-review`, `final-review`) was stopped by the format 6 migration, its file renamed `<NNN>.format5.json`; its plan is reworked.
- The findings file, `loc/state/<NNN>-findings.md` (`references/qa.md`): every finding with its verdict, source and evidence. Status: `open`; `closed`, not judged `fix`; `tested`, with its `test` (named before the fix), passing; `untested`, with a `note` why no test reaches it; `left`, sent through `leftover.py`; `waiting for question`, with its `question`, a complete file in `questions`, until the answer makes it `open` or `closed`. A run that has `loc/state/<NNN>/findings.json` (2.39.16 or older, only the `fix` ones, a JSON list with the same words as keys) keeps it to its end.
- `independent_tests_saved`, `first_reads` (optional): when `loc-qa` saved its own tests, and when it first read the findings file and each source review; written only by `qa_state.py`. A resume keeps them.
- `deferred` (optional, runs started before 1.6): `null`, or the path of the plan's `deferred` file with milestone Suggestions. New runs do not create it: review notes go into the plan (`references/gates.md`).
- `deviations`: `{"milestone": "M2", "rule": 1-4, "note": "<what and why>"}`; rule 4 also has the architect's `"ruling"` line, or `"question": "loc/inbox/NNN-U-question-….md"` when it escalated.
- `next_action`: one concrete step, precise enough for someone who has read nothing else, e.g. `"Build M3: the CSV export in export.py, as the plan says"`. Notes in this file say what was seen ("loc-qa ended without a verdict"), never a guess at who did it or why.

## Resuming

The file exists at the start: validate it (`sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/check_state.py loc/state/<NNN>.json`, exit `0` or fix it), read `next_action`, and continue from there. Say in one line where you resume. Never repeat a recorded step or reset a round counter.

## At the end

`plan` points to the plan's new place in `loc/inbox/done/`, `phase` goes `journal` while the diary entry is written and the commit made, then `done`. `commit` holds what `commit_plan.py` recorded: the hash, `none` (no file outside `loc/` changed), `skipped: <reason>` or `failed: <reason>` (never tried again); `done` needs it. The file stays as the record.
