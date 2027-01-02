#!/usr/bin/env python3
"""Validate a plan execution state file, `loc/state/<NNN>.json`.

`loc-orchestrate` writes the file after every step, so a new session (after
/clear or compaction) resumes from it without asking. Schema, all keys required:

    {
      "plan": "loc/inbox/018-plan-csv-export.md",   # or loc/inbox/done/..., NNN = file name
      "mode": "agent" | "inline" | "subagent",    # agent: the orchestrator agent; inline/subagent: older runs
      "milestone": 1,                            # current one, 1-based
      "phase": "start" | "implement" | "proof" | "search" | "review" | "qa" | "journal" | "done",
      "milestones": [
        {"id": "M1", "status": "pending" | "in_progress" | "done" | "stuck" | "waiting",
         "start": "<snapshot hash>" | null, "end": "<snapshot hash>" | null}
      ],
      "gates": {                                 # "M1/search", "review", "qa"; "M1/proof", "M1/design" from older runs
        "M1/search": {"rounds": 3, "passed": false, "stuck": "plan", "log": "loc/state/018/search-M1.md"},
        "review": {"rounds": 1, "passed": true, "findings": "loc/state/018-findings.md"},
        "qa": {"rounds": 1, "passed": true}
      },
      "deviations": [{"milestone": "M1", "rule": 1-4, "note": "...",
                      "question": "loc/inbox/NNN-U-question-....md"}],   # rule 4: question or ruling
      "next_action": "exactly what to do next",
      "updated": "YYYY-MM-DD HH:MM",
      "questions": [{"file": "loc/inbox/NNN-U-question-....md", "ask": "one line"}],  # optional
      "started_by": "user" | "director",         # optional (older runs): the run's last start; says who resumes after an answer
      "waits_for_plan": "loc/inbox/NNN-plan-....md",  # optional: a paused plan whose files the work left here changes too
      "lost": [...]                              # optional: attempts at lost agent reports, written by lost_report.py
      "pre_user": [...]                          # optional: matters checked before the user, written by pre_user.py
      "documents": [{"answer": "loc/inbox/done/017-question-dll.md", "files": ["loc/PRD.md"]}]
                                                 # optional: documents rewritten during the run after an answer
      "independent_tests_saved": {...}, "first_reads": {...}   # optional: written by qa_state.py
    }

Every question of the plan is in `questions` until its answer is applied; a milestone only an answer can move is
`waiting`. The review, loc-qa and the end start with no milestone `waiting`, and a run with `started_by`
closes (`journal`, `done`) only when `questions` is empty and no finding waits for a question.

The current flow: no checks inside a milestone; the plan's end is the
review (gate `review`), then `loc-qa` (gate `qa`), as
skills/loc-orchestrate/references/qa.md says. The review runs once, fixes
nothing and names its findings file in `findings`: `loc/state/<NNN>-findings.md`,
every finding with every verdict (its form: scripts/qa_state.py). What the judge
called `enough` is `closed` (`challenges D-NN` too in an older run; now it waits for its question like `question`); loc-qa gives each other its outcome (`tested` with `test`,
`untested` with `note`, `left`, `waiting for question` with `question`,
its file), and `journal` and `done` refuse one still `open`, or one that waits
for a question that is incomplete (leftover.py) or not in `questions`. No finding
gets a test or a tested outcome before `independent_tests_saved` and the findings
file's entry in `first_reads`, both written by qa_state.py. A run of 2.39.16 or older
has `loc/state/<NNN>/findings.json`, a list of {"id", "where", "what", "status"} of the
`fix` ones only (`false` with `note` too); one of 2.38 or older fixed within the review
and has no findings file. loc-qa follows the golden rule, as that older review did:
at most 6 rounds (3 alone, 3 with the architect); what is left goes to the
file `leftover.py` wrote (a `U` file, or a stuck file in a course), named in
the gate's `left`. They have no `stuck` or `triage`. A failed round 6 of the
review needs `left`. `journal` and `done` need a review that passed or was
left and loc-qa's verdict; `done` needs the plan's `**Status:**` `done <date>`.
A run without a `review` gate is an older run of format 6, checked as below. Gates of older runs
(`M<n>/red`, `M<n>/code-review`, `final-review`) are unknown: format 6 stops
such a run and its plan is reworked.

Gate rules of a search milestone and of older runs: at most 3 rounds. A milestone gate that used 3 rounds without
passing has `"stuck": "plan"` and a `### M<n> <gate>` heading under the
plan's `## Stuck gates`. A stuck `qa` gate names its `stuck` file (with a
`## qa` section), which must exist in `loc/inbox/` or `loc/inbox/done/`.
Only `qa` has `triage`: the architect's verdicts after it went stuck, in
order, each `retry`, `plan`, `search`, `let go` or `ask`. One `retry` allows
rounds 4-6; `journal` and `done` need a stuck QA's last verdict to be one
of the others, also while `## Stuck gates` of the plan has an open point.
A `M<n>/search` gate (a search milestone) names its iteration log in `log`,
`loc/state/<NNN>/search-M<n>.md`, which exists once the gate passed; missing
the target is not a failure, so it passes whenever the search stopped.
The `qa` gate may keep `verdicts`, the last round's counts
{"confirmed": n, "needs_validation": n, "rejected": n}. `journal` and `done`
need a `qa` gate that passed or went stuck; `done` needs the plan's
`**Status:**` closed (`done <date>`; an older run also `open — QA failed`).

The plan's `## Review notes` section, when present, holds review findings
that are not fixed, one per line: `- suggestion (<gate>): <finding>`,
`- unrealistic (<gate>): <finding> Who produces it: <answer, 3+ words>`,
`- enough (<gate>): <finding> Reason: <the judge's reason, 3+ words>` or
`- let go (architect): <finding>`, where <gate> is `review`, `qa`, `M<n> design` or
`planning` (judged by `loc-planning`); plans of older runs also have
`non-blocking`, `M<n> code-review` and `final-review` lines.

Prints JSON {"state", "ok", "problems": [...]}. Exit 0 when valid, 1 when not,
2 when the file cannot be read or is not JSON.
"""

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import leftover  # noqa: E402
import lost_report  # noqa: E402
import pre_user  # noqa: E402
from qa_state import NEEDED, VERDICT, accepted, parse_findings, traceability  # noqa: E402

KEYS = {"plan", "mode", "milestone", "phase", "milestones", "gates", "deviations",
        "next_action", "updated"}
OPTIONAL = {"commit", "questions", "lost", "pre_user", "documents", "independent_tests_saved", "first_reads",
            "started_by", "waits_for_plan"}
MODES = {"agent", "inline", "subagent"}
PHASES = {"start", "implement", "proof", "search", "review", "qa", "journal", "done"}
STATUSES = {"pending", "in_progress", "done", "stuck", "waiting"}
STARTERS = {"user", "director"}
MAX_ROUNDS = 3
GOLDEN = 6  # the golden rule: 3 rounds alone, 3 with the architect, then leftover.py
TRIAGE = {"retry", "plan", "search", "let go", "ask"}
FINAL = ("plan", "search", "let go", "ask")  # a verdict that ends the triage
VERDICTS = {"confirmed", "needs_validation", "rejected"}
INLINE_MAX = 2
PLAN = re.compile(r"^loc/inbox/(done/)?(\d{3,})-plan-[^/]+\.md$")
GATE = re.compile(r"^(M\d+)/(proof|search|design)$|^(review|qa)$")
SEARCH_LOG = re.compile(r"^loc/state/\d{3,}/search-M\d+\.md$")
LEFT = re.compile(r"^loc/inbox/(done/)?(\d{3,})-(?:U-)?(user|stuck)-[^/]+\.md$")
FINDINGS = re.compile(r"^loc/state/(\d{3,})(?:-findings\.md|/findings\.json)$")  # the .json: 2.39.16 or older
OUTCOMES = {"open": None, "tested": "test", "untested": "note", "false": "note", "left": None,
            "waiting for question": "question"}
WAITING = re.compile(r"^loc/inbox/(done/)?(\d{3,})-(?:U-)?question-[^/]+\.md$")
STUCK = re.compile(r"^loc/inbox/(done/)?(\d{3,})-(U-)?stuck-[^/]+\.md$")
NOTES = "Review notes"
NOTE = re.compile(r"^- (non-blocking|suggestion|unrealistic|enough|let go) \((M\d+ (?:code-review|design)|review|qa|final-review|planning|architect)\): (.+)$")
PRODUCER = re.compile(r"Who produces it:\s*(.+)$")
REASON = re.compile(r"Reason:\s*(.+)$")
QUESTION = re.compile(r"^loc/inbox/(done/)?\d{3,}-(U-)?(question|user)-[^/]+\.md$")
RULING = re.compile(r"\((?:architect|architect and judge|found), \d{4}-\d{2}-\d{2}\)")
HASH = re.compile(r"^[0-9a-f]{7,40}$")
STATUS = re.compile(r"^\*\*Status:\*\*\s*(.*?)\s*$", re.MULTILINE)
COMMIT = re.compile(r"^([0-9a-f]{7,64}|none|(?:skipped|failed): \S.*)\Z")
CLOSED = re.compile(r"^(done\b|open — QA failed)")
ASKED = re.compile(r"^loc/inbox/\d{3,}-((?:U-)?(question|user)-[^/]+\.md|U-checks\.html)$")


def check_questions(data: dict, problems: list) -> None:
    """What the orchestrator agent leaves for the user: `question` files, one each (an older run: the plan's U file or the checks sheet)."""
    items = data.get("questions")
    if items is None:
        return
    if not isinstance(items, list):
        problems.append("questions: expected a list")
        return
    for item in items:
        if not (isinstance(item, dict) and set(item) == {"file", "ask"} and ASKED.match(str(item.get("file")))
                and isinstance(item.get("ask"), str) and item["ask"].strip()):
            problems.append(f'questions: {item!r}: expected {{"file": "loc/inbox/NNN-[U-]question-....md" '
                            '(or "NNN-[U-]user-....md" / "NNN-U-checks.html"), "ask": "<one line>"}')


def check_waiting(data: dict, problems: list) -> None:
    """Who started the run, the plan it waits for, and that nothing waits once the plan goes on to its end."""
    started, other, phase = data.get("started_by"), data.get("waits_for_plan"), data.get("phase")
    if "started_by" in data and started not in STARTERS:
        problems.append(f"started_by: expected one of {sorted(STARTERS)}")
    if other is not None and (not PLAN.match(str(other)) or str(other).split("/")[-1] == str(data.get("plan")).split("/")[-1]):
        problems.append("waits_for_plan: expected the other plan, loc/inbox/NNN-plan-....md")
    milestones = data.get("milestones") if isinstance(data.get("milestones"), list) else []
    waiting = [m.get("id") for m in milestones if isinstance(m, dict) and m.get("status") == "waiting"]
    if waiting and phase in ("review", "qa", "journal", "done"):
        problems.append(f"phase {phase} but milestones still wait for an answer: {waiting}")
    if started and phase in ("journal", "done"):
        if data.get("questions"):
            problems.append("questions: a plan never closes while a question of it waits; apply each answer first")
        if other:
            problems.append("waits_for_plan: a plan never closes while its work waits for another plan")


def check_lost(data: dict, problems: list) -> None:
    """The attempts at lost agent reports (lost_report.py): a sound history, and none unfinished at the end."""
    records = data.get("lost")
    if records is None:
        return
    found = lost_report.validate(records)
    problems.extend(f"lost{problem}" for problem in found)
    if found or data.get("phase") not in ("journal", "done"):
        return
    gates = data.get("gates")
    left = isinstance(gates, dict) and any(isinstance(g, dict) and g.get("left") for g in gates.values())
    latest = {record["task"]: record for record in records if record["role"] != "orchestrator"}
    for task, record in latest.items():
        # The journal writes its entry in this very phase, so its report may still be on its way.
        if record["status"] == "open" and not (record["role"] == "journal" and data["phase"] == "journal"):
            problems.append(f"lost: the {record['role']} report of \"{task}\" is still asked for: {record['next_action']}")
        elif record["status"] == "failed" and not left:
            problems.append(f"lost: the {record['role']} report of \"{task}\" is lost, but no gate names the file "
                            "leftover.py wrote in 'left' (references/qa.md)")


def check_pre_user(data: dict, problems: list) -> None:
    """What would go to the user (pre_user.py): a sound history, and no matter half checked at the end."""
    records = data.get("pre_user")
    if records is None:
        return
    found = pre_user.validate(records)
    problems.extend(f"pre_user{problem}" for problem in found)
    if not found and data.get("phase") in ("journal", "done"):
        problems.extend(f"pre_user: \"{matter}\" is not settled yet: run `package` of pre_user.py or finish its rounds"
                        for matter in pre_user.unsettled(records))


def check_documents(data: dict, problems: list) -> None:
    """The documents an answered outdated decision changed during the run (PRD and CLAUDE.md, frame_draft.py)."""
    items = data.get("documents")
    if items is None:
        return
    if not isinstance(items, list):
        problems.append("documents: expected a list")
        return
    for item in items:
        if not (isinstance(item, dict) and set(item) == {"answer", "files"} and QUESTION.match(str(item["answer"]))
                and isinstance(item["files"], list) and item["files"]
                and all(name in ("loc/PRD.md", "CLAUDE.md") for name in item["files"])):
            problems.append(f'documents: {item!r}: expected {{"answer": "loc/inbox/done/NNN-question-....md", '
                            '"files": ["loc/PRD.md", "CLAUDE.md"]}')


def is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def check_milestones(data: dict, problems: list) -> list:
    items = data.get("milestones")
    if not isinstance(items, list) or not items:
        problems.append("milestones: expected a non-empty list")
        return []
    ids = []
    for index, item in enumerate(items, 1):
        where = f"milestones[{index}]"
        if not isinstance(item, dict):
            problems.append(f"{where}: expected an object")
            continue
        if item.get("id") != f"M{index}":
            problems.append(f"{where}.id: expected 'M{index}', got {item.get('id')!r}")
        if item.get("status") not in STATUSES:
            problems.append(f"{where}.status: expected one of {sorted(STATUSES)}")
        for point in ("start", "end"):
            value = item.get(point, "missing")
            if value is not None and not (isinstance(value, str) and HASH.match(value)):
                problems.append(f"{where}.{point}: expected a snapshot hash or null")
        if item.get("status") == "done" and not (item.get("start") and item.get("end")):
            problems.append(f"{where}: done without start and end snapshots")
        ids.append(f"M{index}")
    return ids


def check_gates(data: dict, ids: list, project: Path, problems: list) -> None:
    gates = data.get("gates")
    if not isinstance(gates, dict):
        problems.append("gates: expected an object")
        return
    milestones = data.get("milestones")
    given_up = {m.get("id") for m in milestones if isinstance(m, dict) and m.get("status") == "stuck"
                } if isinstance(milestones, list) else set()
    for name, gate in gates.items():
        match = GATE.match(name)
        if not match:
            problems.append(f"gates: unknown gate {name!r} (M<n>/search, review, qa; M<n>/proof, M<n>/design of older runs; "
                            "red, code-review and final-review gates belong to runs before loc/ format 6)")
            continue
        if match.group(1) and match.group(1) not in ids:
            problems.append(f"gates.{name}: no such milestone")
        if not isinstance(gate, dict):
            problems.append(f"gates.{name}: expected an object")
            continue
        rounds, passed, stuck = gate.get("rounds"), gate.get("passed"), gate.get("stuck")
        if not is_int(rounds) or rounds < 0:
            problems.append(f"gates.{name}.rounds: expected an integer >= 0")
            continue
        if not isinstance(passed, bool):
            problems.append(f"gates.{name}.passed: expected true or false")
        if name == "review" or (name == "qa" and golden(data)):
            check_golden(name, gate, project, problems, closing=data.get("phase") in ("journal", "done"))
            continue
        triage = gate.get("triage", [])
        if "triage" in gate and name != "qa":
            problems.append(f"gates.{name}.triage: only the qa gate has one")
        elif not (isinstance(triage, list) and all(v in TRIAGE for v in triage)):
            problems.append(f"gates.{name}.triage: expected a list of {sorted(TRIAGE)}")
            triage = []
        elif triage.count("retry") > 1:
            problems.append(f"gates.{name}.triage: retry is allowed once")
        retried = "retry" in triage
        search = match.group(2) == "search"
        limit = GOLDEN if search else MAX_ROUNDS * (2 if retried else 1)
        if rounds > limit:
            problems.append(f"gates.{name}: {rounds} rounds, the limit is {limit}")
        if search:  # stuck by the architect's word before round 4, 5 or 6, or after round 6
            ended = passed is False and rounds >= MAX_ROUNDS and (
                stuck is not None or rounds >= GOLDEN or match.group(1) in given_up)
        else:
            ended = (rounds == MAX_ROUNDS and passed is False) or (retried and rounds > MAX_ROUNDS)
        if ended:
            if stuck == "plan" and name != "qa":
                heading = name.replace("/", " ")
                if heading not in stuck_headings(project, data.get("plan")):
                    problems.append(f"gates.{name}.stuck: the plan's ## Stuck gates has no ### {heading} "
                                    "(references/stuck.md)")
            elif not (isinstance(stuck, str) and STUCK.match(stuck)):
                problems.append(f"gates.{name}: {rounds} rounds and given up, without a stuck record "
                                "(\"plan\" for a milestone, a stuck file for qa)")
            elif not stuck_exists(project, stuck):
                problems.append(f"gates.{name}.stuck: {stuck} does not exist")
            elif data.get("phase") in ("journal", "done"):
                for active in active_handoff_files(project, STUCK.match(stuck).group(2), "stuck"):
                    for problem in leftover.validate_handoff(active):
                        problems.append(
                            f"gates.{name}.stuck ({active.relative_to(project).as_posix()}): {problem}"
                        )
        elif stuck is not None:
            problems.append(f"gates.{name}.stuck: only a gate that failed at least {MAX_ROUNDS} rounds has one")
        if "verdicts" in gate:
            check_verdicts(name, gate["verdicts"], problems)
        if match.group(2) == "search":
            log = gate.get("log")
            if not (isinstance(log, str) and SEARCH_LOG.match(log)):
                problems.append(f"gates.{name}.log: expected loc/state/<NNN>/search-{match.group(1)}.md")
            elif passed is True and not (project / log).is_file():
                problems.append(f"gates.{name}.log: {log} does not exist")


def golden(data: dict) -> bool:
    """A run of the current flow: the review gate comes before loc-qa (older runs had only qa)."""
    return isinstance(data.get("gates"), dict) and "review" in data["gates"]


def handoff_files(project: Path, number: str, kind: str, folders: tuple = ("inbox", "inbox/done")) -> list:
    """Handoff files matching `^{number}-(?:U-)?{kind}-[^/]+\\.md$` in the given `loc/` folders."""
    pattern = re.compile(rf"^{re.escape(number)}-(?:U-)?{re.escape(kind)}-[^/]+\.md$")
    found = []
    for folder in folders:
        directory = project / "loc" / folder
        if directory.is_dir():
            found.extend(p for p in sorted(directory.glob("*.md")) if pattern.match(p.name))
    return found


def active_handoff_files(project: Path, number: str, kind: str) -> list:
    """Active (non-done) handoff files in `loc/inbox/` matching number and kind (`U-` optional)."""
    return handoff_files(project, number, kind, ("inbox",))


def check_golden(name: str, gate: dict, project: Path, problems: list, closing: bool = False) -> None:
    """The review and loc-qa gates: at most 6 rounds, then what is left goes to leftover.py's file."""
    rounds, passed, left = gate["rounds"], gate.get("passed"), gate.get("left")
    for key in ("stuck", "triage"):
        if key in gate:
            problems.append(f"gates.{name}.{key}: the golden rule has no {key}; "
                            "what is left goes to the file leftover.py names, in 'left'")
    if "verdicts" in gate:
        check_verdicts(name, gate["verdicts"], problems)
    if rounds > GOLDEN:
        problems.append(f"gates.{name}: {rounds} rounds, the limit is {GOLDEN}")
    if left is None:
        if name == "review" and passed is False and rounds >= GOLDEN:
            problems.append(f"gates.{name}: {GOLDEN} failed rounds without 'left', "
                            "the file leftover.py wrote (references/qa.md)")
        return
    match = LEFT.match(str(left))
    if not match:
        problems.append(f"gates.{name}.left: expected loc/inbox/NNN-[U-]user-....md or NNN-[U-]stuck-....md")
    elif not handoff_files(project, match.group(2), match.group(3)):
        problems.append(f"gates.{name}.left: {left} does not exist")
    elif closing:
        for active in active_handoff_files(project, match.group(2), match.group(3)):
            for problem in leftover.validate_handoff(active):
                problems.append(
                    f"gates.{name}.left ({active.relative_to(project).as_posix()}): {problem}"
                )


def check_independence(data: dict, problems: list) -> None:
    """loc-qa's tests are saved before it reads any finding (written by qa_state.py)."""
    saved, reads = data.get("independent_tests_saved"), data.get("first_reads", {})
    tests = saved.get("tests") if isinstance(saved, dict) else None
    if saved is not None and not (isinstance(saved, dict) and isinstance(saved.get("at"), str)
                                  and (isinstance(tests, list) and tests or saved.get("none"))):
        problems.append('independent_tests_saved: expected {"at", "tests" or "none"}, written by qa_state.py saved')
        return
    if not (isinstance(reads, dict) and all(isinstance(at, str) for at in reads.values())):
        problems.append("first_reads: expected {file: time}, written by qa_state.py read")
        return
    for rel, at in reads.items():
        if saved is None or at < saved["at"]:
            problems.append(f"first_reads: {rel} was read before the independent tests were saved")


def load_findings(path: Path, rel: str, problems: list):
    """The findings, or None when the file cannot be read; what every finding must hold is checked here."""
    try:
        text = path.read_text(encoding="utf-8-sig")
        items = json.loads(text) if path.suffix == ".json" else None
    except (OSError, ValueError) as error:
        problems.append(f"gates.review.findings: {rel} cannot be read: {error}")
        return None
    if path.suffix == ".json":
        if not isinstance(items, list):
            problems.append(f"{rel}: expected a list")
            return None
        good = [isinstance(item, dict) and all(isinstance(item.get(key), str) and item[key].strip()
                                               for key in ("id", "where", "what", "status")) for item in items]
        problems.extend(f'{rel} [{index}]: expected "id", "where", "what" and "status", each a text'
                        for index, ok in enumerate(good, 1) if not ok)
        return [item for item, ok in zip(items, good) if ok]
    items, found = parse_findings(text)
    problems.extend(f"{rel} {problem}" for problem in found)
    for item in items:
        problems.extend(f"{rel} {item['id']}: needs {key!r}" for key in NEEDED if not item.get(key))
        verdict = VERDICT.match(item.get("verdict", ""))
        if item.get("verdict") and not verdict:
            problems.append(f"{rel} {item['id']}: verdict {item['verdict']!r}, expected fix, enough, challenges D-NN, "
                            "question or none (never judged), then ` — <the judge's reason>`")
        elif verdict and item.get("status"):
            challenged = verdict.group(1).startswith("challenges")
            settled = challenged or verdict.group(1).startswith("enough")
            if challenged and item["status"] == "waiting for question":
                pass  # the user is asked before loc-qa; the answer makes the verdict `fix` or `enough`
            elif settled and item["status"] != "closed":
                problems.append(f"{rel} {item['id']}: judged {verdict.group(1)!r}, it is `closed`, never worked on")
            elif not settled and item["status"] == "closed":
                problems.append(f"{rel} {item['id']}: the judge's `{verdict.group(1)}` is never `closed`")
    return [item for item in items if item.get("status")]


def check_findings(data: dict, project: Path, problems: list) -> None:
    """The review's findings file: well formed, blind until the tests are saved, nothing `open` once loc-qa is over."""
    gates = data["gates"]
    review, phase = gates.get("review"), data.get("phase")
    if not isinstance(review, dict):
        return
    where = "gates.review.findings"
    rel = review.get("findings")
    if rel is None:
        # An older run fixed within the review: from round 2 its gate holds "review_from". `rounds` alone
        # proves nothing: a review cut and started again counts two rounds in the new flow as well.
        older = "review_from" in review and finished_gate(review)
        if review.get("rounds") and not older and phase in ("qa", "journal"):
            problems.append(f"{where}: name the findings file, loc/state/<NNN>-findings.md, "
                            "with `None.` when nothing was found (references/qa.md)")
        return
    match = FINDINGS.match(str(rel))
    plan = PLAN.match(str(data.get("plan")))
    if not match or (plan and match.group(1) != plan.group(2)):
        problems.append(f"{where}: expected loc/state/<this plan's number>-findings.md")
        return
    items = load_findings(project / rel, rel, problems)
    if items is None:
        return
    markdown = rel.endswith(".md")
    outcomes = OUTCOMES
    if markdown:
        outcomes = {**{key: value for key, value in OUTCOMES.items() if key != "false"}, "closed": None}
    seen, worked = set(), []
    for item in items:
        name, status = item["id"], item["status"]
        if name in seen:
            problems.append(f"{rel}: {name} is there twice")
        seen.add(name)
        if status not in outcomes:
            problems.append(f"{rel} {name}: status {status!r}, expected one of {sorted(outcomes)}")
            continue
        if status in ("tested", "untested") or item.get("test"):
            worked.append(name)
        key = outcomes[status]
        if key and not (isinstance(item.get(key), str) and item[key].strip()):
            problems.append(f"{rel} {name}: {status} needs {key!r}")
        if phase in ("journal", "done"):
            if status == "open":
                problems.append(f"{rel} {name}: still open; loc-qa gives every finding its outcome (references/qa.md)")
            elif status == "left" and not any(isinstance(g, dict) and g.get("left") for g in gates.values()):
                problems.append(f"{rel} {name}: left, but no gate names the file leftover.py wrote in 'left'")
            elif status == "waiting for question" and data.get("started_by"):
                problems.append(f"{rel} {name}: its question has no applied answer; the plan does not close before it")
            elif status == "waiting for question" and item.get(key):
                problems.extend(f"{rel} {name}: {problem}" for problem in waiting_problems(data, project, item[key]))
    if markdown and phase in ("journal", "done"):
        check_traced(data, project, rel, items, problems)
    if markdown and worked:
        reads = data.get("first_reads")
        if not data.get("independent_tests_saved"):
            problems.append(f"{rel} {worked[0]}: worked on, but 'independent_tests_saved' is missing: loc-qa's own tests "
                            "come first (qa_state.py saved)")
        elif not (isinstance(reads, dict) and rel in reads):
            problems.append(f"{rel} {worked[0]}: worked on, but 'first_reads' does not name {rel} (qa_state.py read)")


def check_traced(data: dict, project: Path, rel: str, items: list, problems: list) -> None:
    """Once loc-qa is over: every accepted finding, of this review and of an earlier one the plan was made
    from, names its criterion and the result of its test or check now."""
    text = plan_text(project, data.get("plan"))
    criteria = set(re.findall(r"^- (AC-\d{2,})", text, re.M))
    for item in items:
        if item["status"] not in ("tested", "untested"):
            continue
        for key in ("requirement", "result"):
            if not item.get(key):
                problems.append(f"{rel} {item['id']}: {item['status']} needs {key!r}")
        if item.get("requirement") and criteria and not criteria & set(re.findall(r"AC-\d{2,}", item["requirement"])):
            problems.append(f"{rel} {item['id']}: 'requirement' names no AC-NN of the plan")
    if traceability(text) is None:  # a plan older than the section
        return
    reads = data.get("first_reads") or {}
    unread = set()
    for ref in accepted(text):
        cited = [item for item in items if re.search(rf"\b{re.escape(ref)}(?!\d)", item.get("source", ""))]
        if not cited:
            problems.append(f"{rel}: {ref} of the plan's ## Review traceability is in no finding's `**Source:**`")
        elif all(item["status"] == "closed" for item in cited):
            problems.append(f"{rel}: {ref} is accepted, it cannot be closed")
        number = ref.split(" ")[0]
        if not any(re.search(rf"/{number}-(?:U-)?review-", name) for name in reads):
            unread.add(number)
    problems.extend(f"{rel}: 'first_reads' does not name the review {number} (qa_state.py read --review {number})"
                    for number in sorted(unread))


def waiting_problems(data: dict, project: Path, question) -> list:
    """A finding that waits for the user's answer needs a complete question file that is still asked."""
    match = WAITING.match(str(question))
    if not match:
        return [f"question {question!r}: expected loc/inbox/NNN-[U-]question-....md"]
    number = match.group(2)
    active = active_handoff_files(project, number, "question")
    if not active:  # answered and used since: its file is history
        return [] if handoff_files(project, number, "question") else [f"question {question} does not exist"]
    path, plan = active[0], PLAN.match(str(data.get("plan")))
    where = path.relative_to(project).as_posix()
    problems = [f"{where}: {problem}" for problem in leftover.validate_handoff(path)]
    if problems:
        return problems
    source = leftover.SOURCE.search(path.read_text(encoding="utf-8")).group(1)
    if plan and not re.search(rf"\b{plan.group(2)}-plan-", source):
        problems.append(f"{where}: **Source:** does not name plan {plan.group(2)}")
    asked = {found.group(2) for item in data.get("questions") or [] if isinstance(item, dict)
             and (found := WAITING.match(str(item.get("file"))))}
    if number not in asked and not leftover.answered(path):
        problems.append(f"{where} is not in 'questions'")
    return problems


def check_verdicts(name: str, verdicts, problems: list) -> None:
    """The last round's finding verdicts, kept by the qa gate."""
    if name not in ("review", "qa"):
        problems.append(f"gates.{name}.verdicts: only the review and qa gates have them")
    elif not (isinstance(verdicts, dict) and set(verdicts) == VERDICTS
              and all(is_int(v) and v >= 0 for v in verdicts.values())):
        problems.append(f"gates.{name}.verdicts: expected counts >= 0 of {sorted(VERDICTS)}")


def stuck_section(project: Path, plan) -> list:
    """Lines of the plan's `## Stuck gates`, where a stuck milestone or QA gate keeps its record."""
    lines, inside = [], False
    for line in plan_text(project, plan).splitlines():
        if line.startswith("## "):
            inside = line[3:].strip() == "Stuck gates"
        elif inside:
            lines.append(line)
    return lines


def stuck_headings(project: Path, plan) -> set:
    return {line[4:].strip() for line in stuck_section(project, plan) if line.startswith("### ")}


def open_points(project: Path, plan) -> list:
    """Points under `**Remains:**` in `## Stuck gates` not yet marked resolved."""
    points, remains = [], False
    for line in stuck_section(project, plan):
        if line.startswith("**Remains:**"):
            remains = True
        elif line.startswith(("**", "#")) or not line.strip():
            remains = False
        elif remains and line.startswith("- ") and "\u2705" not in line:
            points.append(line)
    return points


def stuck_exists(project: Path, stuck: str) -> bool:
    """By number: the file may have moved to done/ or gained or lost its `U` since."""
    number = STUCK.match(stuck).group(2)
    return bool(handoff_files(project, number, "stuck"))


def plan_text(project: Path, plan) -> str:
    for rel in (str(plan), str(plan).replace("loc/inbox/done/", "loc/inbox/", 1),
                str(plan).replace("loc/inbox/", "loc/inbox/done/", 1)):
        try:
            return (project / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
    return ""


def finished_gate(gate) -> bool:
    return isinstance(gate, dict) and (gate.get("passed") is True or bool(gate.get("stuck"))
                                       or bool(gate.get("left")))


def check_end(data: dict, project: Path, problems: list) -> None:
    """A finished run went through the QA step and closed the plan."""
    if data.get("phase") not in ("journal", "done"):
        return
    gates = data.get("gates") if isinstance(data.get("gates"), dict) else {}
    plan = data.get("plan")
    qa = gates.get("qa")
    if golden(data):
        if not finished_gate(gates.get("review")):
            problems.append("gates.review: journal and done need a review that passed or was left")
        if not finished_gate(qa) and not (isinstance(qa, dict) and qa.get("passed") is False):
            problems.append("gates.qa: journal and done need loc-qa's verdict")
        status = STATUS.search(plan_text(project, plan))
        if data.get("phase") == "done" and not (status and status.group(1).startswith("done")):
            problems.append("plan: phase done but the plan's **Status:** is not 'done <date>' "
                            "(a plan always closes to done; unmet criteria go under ## Resolution)")
        return
    if not finished_gate(qa):
        problems.append("gates.qa: journal and done need a QA step that passed or went stuck")
    elif qa.get("passed") is not True and (qa.get("triage") or ["retry"])[-1] not in FINAL:
        problems.append("gates.qa.triage: a stuck QA step needs the architect's last verdict, "
                        "plan, search, let go or ask (references/stuck.md)")
    elif open_points(project, plan) and (qa.get("triage") or ["retry"])[-1] not in FINAL:
        problems.append("gates.qa.triage: ## Stuck gates of the plan still has an open point; "
                        "the architect's triage must end in plan, search, let go or ask (references/stuck.md)")
    status = STATUS.search(plan_text(project, plan))
    if data.get("phase") == "done" and not (status and CLOSED.match(status.group(1))):
        problems.append("plan: phase done but the plan's **Status:** is not 'done <date>' "
                        "or 'open — QA failed' (close the plan, step 3 of the end)")


def check_notes(data: dict, project: Path, problems: list) -> None:
    section = None
    for number, line in enumerate(plan_text(project, data.get("plan")).splitlines(), 1):
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        if section != NOTES or not line.strip():
            continue
        match = NOTE.match(line)
        if not match:
            problems.append(f"plan line {number}: in ## {NOTES} expected "
                            "'- suggestion (<gate>): ...', "
                            "'- unrealistic (<gate>): ... Who produces it: ...' "
                            "'- enough (<gate>): ... Reason: ...' or '- let go (architect): ...'")
        elif match.group(1) == "unrealistic":
            producer = PRODUCER.search(match.group(3))
            if not producer or len(producer.group(1).split()) < 3:
                problems.append(f"plan line {number}: an unrealistic finding needs 'Who produces it:' "
                                "and who or what produces that input (3+ words)")
        elif match.group(1) == "enough":
            reason = REASON.search(match.group(3))
            if not reason or len(reason.group(1).split()) < 3:
                problems.append(f"plan line {number}: an enough finding needs 'Reason:' "
                                "and the judge's reason (3+ words)")


def check_deviations(data: dict, ids: list, problems: list) -> None:
    items = data.get("deviations")
    if not isinstance(items, list):
        problems.append("deviations: expected a list")
        return
    for index, item in enumerate(items, 1):
        where = f"deviations[{index}]"
        if not isinstance(item, dict):
            problems.append(f"{where}: expected an object")
            continue
        if item.get("milestone") not in ids:
            problems.append(f"{where}.milestone: expected one of {ids}")
        rule = item.get("rule")
        if not is_int(rule) or not 1 <= rule <= 4:
            problems.append(f"{where}.rule: expected 1-4")
        if not (isinstance(item.get("note"), str) and item["note"].strip()):
            problems.append(f"{where}.note: expected text")
        asked = isinstance(item.get("question"), str) and QUESTION.match(item["question"])
        ruled = isinstance(item.get("ruling"), str) and RULING.search(item["ruling"])
        if rule == 4 and not (asked or ruled):
            problems.append(f"{where}: rule 4 (architecture) needs the architect's 'ruling' "
                            "('<what> — <why> — cost if wrong: <…> (architect, <date>)') or, "
                            "when it escalated, a question file in 'question'")


def check(path: Path, data) -> list:
    if not isinstance(data, dict):
        return ["expected a JSON object"]
    problems = []
    missing, extra = KEYS - set(data), set(data) - KEYS - OPTIONAL
    if missing:
        problems.append(f"missing keys: {sorted(missing)}")
    if extra:
        problems.append(f"unknown keys: {sorted(extra)}")

    match = PLAN.match(str(data.get("plan")))
    if not match:
        problems.append("plan: expected loc/inbox/NNN-plan-<topic>.md or loc/inbox/done/...")
    elif match.group(2) != path.stem:
        problems.append(f"plan: number {match.group(2)} does not match the file name {path.name}")
    if data.get("mode") not in MODES:
        problems.append(f"mode: expected one of {sorted(MODES)}")
    if data.get("phase") not in PHASES:
        problems.append(f"phase: expected one of {sorted(PHASES)}")

    check_questions(data, problems)
    check_waiting(data, problems)
    check_lost(data, problems)
    ids = check_milestones(data, problems)
    switched = any(isinstance(item, dict) and item.get("rule") == 3 for item in data.get("deviations") or [])
    if data.get("mode") == "inline" and len(ids) > INLINE_MAX and not switched:
        problems.append(f"mode: inline is for {INLINE_MAX} milestones at most, this plan has {len(ids)}: "
                        "use subagent, or record why you switched as a deviation (rule 3)")
    current = data.get("milestone")
    if not is_int(current) or not 1 <= current <= max(len(ids), 1):
        problems.append(f"milestone: expected 1..{len(ids)}")
    if data.get("phase") == "done":
        open_ = [m.get("id") for m in data.get("milestones") or []
                 if isinstance(m, dict) and m.get("status") not in ("done", "stuck")]
        if open_:
            problems.append(f"phase done but milestones still open: {open_}")
        if not COMMIT.match(str(data.get("commit"))):
            problems.append("commit: phase done needs the commit_plan.py result "
                            "(a hash, 'none', 'skipped: <reason>' or 'failed: <reason>')")

    # loc/state/NNN.json -> the project root is two levels up.
    project = path.resolve().parent.parent.parent
    check_gates(data, ids, project, problems)
    if golden(data):
        check_findings(data, project, problems)
        check_independence(data, problems)
    check_end(data, project, problems)
    check_notes(data, project, problems)
    check_deviations(data, ids, problems)

    if not (isinstance(data.get("next_action"), str) and data["next_action"].strip()):
        problems.append("next_action: expected non-empty text")
    try:
        datetime.datetime.strptime(str(data.get("updated")), "%Y-%m-%d %H:%M")
    except ValueError:
        problems.append("updated: expected YYYY-MM-DD HH:MM")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("state", type=Path, help="state file, e.g. loc/state/018.json")
    args = parser.parse_args()
    try:
        # utf-8-sig: some editors on Windows add a BOM to a perfectly valid file.
        data = json.loads(args.state.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, ValueError) as error:
        print(json.dumps({"state": args.state.as_posix(), "ok": False, "error": str(error)}))
        return 2
    problems = check(args.state, data)
    print(json.dumps({"state": args.state.as_posix(), "ok": not problems, "problems": problems}, indent=2))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
