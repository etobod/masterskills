"""Tests for scripts/check_state.py: the plan execution state file."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Scratch projects stay inside the repository (nothing is written outside it), in an ignored directory.
SCRATCH = ROOT / "tmp" / "scratch" / "tests"
sys.path.insert(0, str(ROOT / "scripts"))

import check_state  # noqa: E402


def finding(status: str = "open", verdict: str = "fix — breaks AC-01", more: str = "") -> str:
    """A findings file with one finding."""
    return (f"# 007 — Findings\n\n## F1\n**Status:** {status}\n**Verdict:** {verdict}\n**Where:** app.py:3\n"
            f"**What:** wrong greeting\n**Source:** code-review\n**Evidence:** `app.py:3` returns early\n{more}")


def state(gates: dict) -> dict:
    return {
        "plan": "loc/inbox/007-plan-powitania.md",
        "mode": "inline",
        "milestone": 1,
        "phase": "proof",
        "milestones": [{"id": "M1", "status": "in_progress", "start": "abc1234", "end": None}],
        "gates": gates,
        "deviations": [],
        "next_action": "Run the M1 proof: python -m unittest; expected OK",
        "updated": "2026-09-28 16:00",
    }


PLAN = """**Status:** done 2026-10-16

## Acceptance criteria
- AC-01: `greet("Ann", "pl")` returns `"Cześć, Ann"`

## Milestones

### M1 — powitanie
**Proof:** `python -m unittest` → `OK`
"""

COMPLETE_USER = """# 008 — Plan 007: for you

**Type:** user
**Source:** loc/inbox/done/007-plan-powitania.md

## Errors
- `app.py:4` — drops the last row; suggest: check the loop bound

## To look at

## Resolution
<the user's answers and ratings, each with the date>
"""

COMPLETE_STUCK = """# 008 — Plan 007: left after round 6

**Type:** stuck
**Source:** loc/inbox/done/007-plan-powitania.md

## Left after round 6

### What remains
- `app.py:4` — drops the last row; suggest: check the loop bound

## Resolution
<what closed it>
"""

COMPLETE_QUESTION = """# 009 — Which separator?

**Type:** question
**Source:** loc/inbox/007-plan-powitania.md
**Next action:** set the separator in `export.py:4` and test it

## Question
Which separator does the export use?

## Context
`export.py:4` writes commas; the criterion names none.

## Options
- **A (recommended)** — a semicolon; costs one line
- **B** — a comma, as today

## Where it came up
- 2026-12-31 — plan 007, `export.py:4`

## Resolution
<empty until answered: the answer (word for word, when short) and where it was applied>
"""


class CheckStateTest(unittest.TestCase):
    def run_check(self, data: dict, plan: str = None, files: tuple = (), contents: dict = None) -> tuple:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, project, True)
        path = project / "loc" / "state" / "007.json"
        path.parent.mkdir(parents=True)
        if plan is not None:
            (project / "loc" / "inbox" / "done").mkdir(parents=True)
            (project / "loc" / "inbox" / "done" / "007-plan-powitania.md").write_text(plan, encoding="utf-8")
        for rel in files:
            (project / rel).parent.mkdir(parents=True, exist_ok=True)
            text = (contents or {}).get(rel, "# 008\n")
            (project / rel).write_text(text, encoding="utf-8")
        path.write_text(json.dumps(data), encoding="utf-8")
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "check_state.py"), str(path)],
                                capture_output=True, text=True, encoding="utf-8")
        return result.returncode, json.loads(result.stdout)

    def test_inline_is_for_two_milestones_at_most(self):
        def milestones(n):
            return [{"id": f"M{i}", "status": "pending", "start": None, "end": None} for i in range(1, n + 1)]
        three = {**state({}), "milestones": milestones(3)}
        code, out = self.run_check(three)
        self.assertEqual(code, 1)
        self.assertTrue(any(p.startswith("mode: inline") for p in out["problems"]), out)
        switched = {**three, "deviations": [{"milestone": "M1", "rule": 3, "note": "Switched to inline: M2 and M3 are one-line fixes."}]}
        code, out = self.run_check(switched)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.run_check({**state({}), "milestones": milestones(2)})[0], 0)
        self.assertEqual(self.run_check({**three, "mode": "subagent"})[0], 0)

    def test_stuck_milestone_is_recorded_in_the_plan(self):
        plan = ("**Status:** done 2026-10-22\n\n## Milestones\n\n### M1 — powitanie\n**Proof:** `x` → `1`\n\n"
                "## Stuck gates\n\n### M1 proof\n**Remains:**\n{point}\n**Rounds:**\n1. x\n"
                "**Continued with:** the last fix; rounds went in circles: no\n\n## Resolution\n")
        gates = {"M1/proof": {"rounds": 3, "passed": False, "stuck": "plan"},
                 "qa": {"rounds": 1, "passed": True, "stuck": None}}
        data = {**state(gates), "phase": "done", "commit": "skipped: test",
                "milestones": [{"id": "M1", "status": "stuck", "start": "abc1234", "end": "def5678"}]}
        resolved = plan.format(point="- ✅ resolved in the QA step: `app.py:3`")
        code, out = self.run_check(data, plan=resolved)
        self.assertEqual(code, 0, out)
        missing = resolved.replace("### M1 proof", "### M1 design")
        code, out = self.run_check(data, plan=missing)
        self.assertEqual(code, 1)
        self.assertTrue(any("### M1 proof" in p for p in out["problems"]), out)
        open_point = plan.format(point="- `app.py:3` — still parses 05:00")
        code, out = self.run_check(data, plan=open_point)
        self.assertEqual(code, 1)
        self.assertTrue(any("triage" in p for p in out["problems"]), out)
        triaged = {**gates, "qa": {**gates["qa"], "triage": ["plan"]}}
        code, out = self.run_check({**data, "gates": triaged}, plan=open_point)
        self.assertEqual(code, 0, out)

    def test_a_failing_search_follows_the_golden_rule(self):
        plan = ("**Status:** open\n\n## Milestones\n\n### M1 — x\n**Kind:** search\n\n"
                "## Stuck gates\n\n### M1 search\n**Remains:**\n- `s.py:4` — exits 1\n**Rounds:**\n1. x\n\n## Resolution\n")

        def check(rounds, stuck=None, status="in_progress"):
            gate = {"rounds": rounds, "passed": False, "stuck": stuck, "log": "loc/state/018/search-M1.md"}
            data = {**state({"M1/search": gate}),
                    "milestones": [{"id": "M1", "status": status, "start": "abc1234", "end": None}]}
            code, out = self.run_check(data, plan=plan)
            return [p for p in out["problems"] if "M1/search" in p]
        for rounds in (3, 4, 5):
            self.assertEqual(check(rounds), [], rounds)  # the architect said continue
            self.assertEqual(check(rounds, "plan", "stuck"), [], rounds)  # it said stuck
            self.assertTrue(check(rounds, None, "stuck"), rounds)
        self.assertTrue(check(6))
        self.assertEqual(check(6, "plan", "stuck"), [])
        self.assertTrue(check(7, "plan", "stuck"))
        self.assertTrue(check(2, "plan"))

    def test_rule_four_needs_a_ruling_or_a_question(self):
        base = {"milestone": "M1", "rule": 4, "note": "a new cache module"}
        code, out = self.run_check({**state({}), "deviations": [base]})
        self.assertEqual(code, 1)
        self.assertTrue(any("rule 4" in p for p in out["problems"]), out)
        ruling = "one cache module — fewer reads — cost if wrong: one file (architect, 2026-10-22)"
        self.assertEqual(self.run_check({**state({}), "deviations": [{**base, "ruling": ruling}]})[0], 0)
        for name in ("008-U-user-plan-005-cache.md", "008-U-question-cache.md"):  # an older run's; the question's own
            asked = {**base, "question": f"loc/inbox/{name}"}
            self.assertEqual(self.run_check({**state({}), "deviations": [asked]})[0], 0, name)

    def test_a_run_never_ends_with_a_matter_half_checked(self):  # PRD 1.2.2
        record = {"matter": "which separator", "kind": "question", "when": "end", "date": "2026-12-31",
                  "next_action": "wait", "rounds": []}
        for phase, records, expected in (("review", [record], None), ("journal", [record], "`package`"),
                                         ("journal", [{"matter": "x"}], "expected matter")):
            with self.subTest(phase=phase, expected=expected):
                found = []
                check_state.check_pre_user({"phase": phase, "pre_user": records}, found)
                self.assertEqual(bool(found), expected is not None, found)
                self.assertIn(expected or "", " ".join(found))

    def test_a_line_of_the_pre_user_check_is_a_ruling(self):
        for ruling, sound in (("which → a comma [a.py:1; judge: Goal] (architect and judge, 2026-12-31)", True),
                              ("which → a comma [D-03] (found, 2026-12-31)", True), ("a comma", False)):
            with self.subTest(ruling=ruling):
                found = []
                check_state.check_deviations({"deviations": [{"milestone": "M1", "rule": 4, "note": "x", "ruling": ruling}]},
                                             ["M1"], found)
                self.assertEqual(not found, sound, found)

    def test_updated_documents_name_their_answer(self):  # PRD 1.2.2.3, during loc-orchestrate
        good = {"answer": "loc/inbox/done/017-question-dll.md", "files": ["loc/PRD.md"]}
        for items, sound in (([good], True), ([{**good, "files": []}], False), ([{**good, "files": ["app.py"]}], False),
                             ([{**good, "answer": "chat"}], False), ("x", False)):
            with self.subTest(items=items):
                found = []
                check_state.check_documents({"documents": items}, found)
                self.assertEqual(not found, sound, found)
        self.assertIn("documents", check_state.OPTIONAL)

    def test_unknown_gate_is_rejected(self):
        # Gates of runs before loc/ format 6 are unknown too: format 6 stops those runs.
        for name in ("M1/green", "M1/red", "M1/code-review", "final-review"):
            code, out = self.run_check(state({name: {"rounds": 1, "passed": True, "stuck": None}}))
            self.assertEqual(code, 1, name)
            self.assertIn("unknown gate", "\n".join(out["problems"]))

    def test_review_key_of_an_older_run_is_unknown(self):
        code, out = self.run_check({**state({}), "review": "milestone"})
        self.assertEqual(code, 1)
        self.assertIn("unknown keys: ['review']", out["problems"])

    def test_design_gate_and_its_notes_are_valid(self):
        # references/design.md records the light design review as M<n>/design, its notes as (M<n> design).
        code, out = self.run_check(state({"M1/design": {"rounds": 1, "passed": True, "stuck": None}}))
        self.assertEqual(code, 0, out)
        plan = self.with_notes("- suggestion (M1 design): the header sits closer to the menu than to the text")
        code, out = self.run_check(self.finished("done", {"qa": {"rounds": 1, "passed": True, "stuck": None}}), plan)
        self.assertEqual(code, 0, out)

    def test_search_gate_names_its_log(self):
        log = "loc/state/007/search-M1.md"
        running = {**state({"M1/search": {"rounds": 1, "passed": False, "stuck": None, "log": log}}),
                   "phase": "search"}
        code, out = self.run_check(running)
        self.assertEqual(code, 0, out)
        passed = state({"M1/search": {"rounds": 1, "passed": True, "stuck": None, "log": log}})
        code, out = self.run_check(passed)
        self.assertEqual(code, 1)
        self.assertIn("does not exist", "\n".join(out["problems"]))
        self.assertEqual(self.run_check(passed, files=(log,))[0], 0)
        code, out = self.run_check(state({"M1/search": {"rounds": 1, "passed": False, "stuck": None}}))
        self.assertEqual(code, 1)
        self.assertIn("search-M1.md", "\n".join(out["problems"]))

    def test_gate_of_a_missing_milestone_is_rejected(self):
        code, out = self.run_check(state({"M2/proof": {"rounds": 0, "passed": False, "stuck": None}}))
        self.assertEqual(code, 1)
        self.assertIn("no such milestone", "\n".join(out["problems"]))

    def finished(self, phase: str, gates: dict) -> dict:
        """A run past its last milestone, whose milestone gate passed."""
        passed = {"rounds": 1, "passed": True, "stuck": None}
        data = state({"M1/proof": passed, **gates})
        data.update(plan="loc/inbox/done/007-plan-powitania.md", phase=phase)
        data["milestones"][0].update(status="done", end="def5678")
        if phase == "done":
            data["commit"] = "0123abc"
        return data

    def test_review_and_qa_follow_the_golden_rule(self):  # 024 B-54, B-58
        left = "loc/inbox/008-U-user-plan-007-powitania.md"
        stuck = "loc/inbox/008-stuck-plan-007-powitania.md"
        good = (
            ({"review": {"rounds": 2, "passed": True}, "qa": {"rounds": 1, "passed": True}}, "done", ()),
            ({"review": {"rounds": 6, "passed": False, "left": left},
              "qa": {"rounds": 6, "passed": False, "left": left}}, "done", (left,)),
            # Older than 2.39: fixed within the review, whose gate holds "review_from" from round 2.
            ({"review": {"rounds": 6, "passed": False, "left": stuck, "review_from": "a" * 40},
              "qa": {"rounds": 0, "passed": True}}, "journal", (stuck,)),
            ({"review": {"rounds": 4, "passed": False}}, "review", ()),
        )
        for gates, phase, files in good:
            contents = {f: COMPLETE_STUCK if "-stuck-" in f else COMPLETE_USER for f in files}
            code, out = self.run_check(self.finished(phase, gates), PLAN, files, contents)
            self.assertEqual(code, 0, (gates, out))
        bad = (
            ({"review": {"rounds": 7, "passed": True}, "qa": {"rounds": 1, "passed": True}}, "done", (),
             "the limit is 6"),
            ({"review": {"rounds": 6, "passed": False}}, "qa", (), "without 'left'"),
            ({"review": {"rounds": 6, "passed": False, "left": left}}, "qa", (), "does not exist"),
            ({"review": {"rounds": 3, "passed": False, "stuck": "plan"}}, "review", (), "no stuck"),
            ({"review": {"rounds": 6, "passed": False, "left": "loc/inbox/008-deferred-x.md"}}, "qa", (),
             "expected loc/inbox/NNN-[U-]user"),
            ({"review": {"rounds": 2, "passed": True}}, "journal", (), "loc-qa's verdict"),
            ({"qa": {"rounds": 1, "passed": True}, "review": {"rounds": 2, "passed": False}}, "journal", (),
             "review that passed or was left"),
        )
        for gates, phase, files, problem in bad:
            code, out = self.run_check(self.finished(phase, gates), PLAN, files)
            self.assertEqual(code, 1, gates)
            self.assertIn(problem, "\n".join(out["problems"]))
        closed_open = PLAN.replace("done 2026-10-16", "open — QA failed", 1)
        gates = {"review": {"rounds": 1, "passed": True}, "qa": {"rounds": 1, "passed": False, "left": left}}
        code, out = self.run_check(self.finished("done", gates), closed_open, (left,))
        self.assertIn("always closes to done", "\n".join(out["problems"]))

    def findings_check(self, phase: str, items, review: dict = None, qa: dict = None) -> str:
        """The problems check_state.py reports for a run whose findings file holds `items`."""
        rel = "loc/state/007/findings.json"
        data = self.finished(phase, {"review": {"rounds": 1, "passed": True, "findings": rel, **(review or {})},
                                     "qa": {"rounds": 1, "passed": True, **(qa or {})}})
        if phase == "qa":
            del data["gates"]["qa"]
        SCRATCH.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            path = Path(tmp) / rel
            path.parent.mkdir(parents=True)
            path.write_text(items if isinstance(items, str) else json.dumps(items), encoding="utf-8")
            problems = []
            check_state.check_findings(data, Path(tmp), problems)
        return "\n".join(problems)

    def test_a_finding_keeps_its_outcome_until_the_plan_is_done(self):  # 033 B-70, AC-70, AC-71
        def item(status: str, **more) -> dict:
            return {"id": "F1", "where": "app.py:3", "what": "wrong greeting", "status": status, **more}

        self.assertEqual(self.findings_check("journal", []), "")
        self.assertEqual(self.findings_check("qa", [item("open")]), "")
        for phase in ("journal", "done"):
            self.assertIn("F1: still open", self.findings_check(phase, [item("open")]))
        self.assertEqual(self.findings_check("journal", [item("tested", test="test_app.py::test_hi")]), "")
        self.assertIn("tested needs 'test'", self.findings_check("journal", [item("tested")]))
        for status in ("untested", "false"):
            self.assertIn(f"{status} needs 'note'", self.findings_check("journal", [item(status)]))
            self.assertEqual(self.findings_check("journal", [item(status, note="why")]), "")
        self.assertIn("no gate names the file", self.findings_check("journal", [item("left")]))
        self.assertEqual(self.findings_check("journal", [item("left")], qa={"left": "loc/inbox/008-U-x.md"}), "")

    def test_a_waiting_milestone_keeps_the_plan_from_its_end(self):
        gates = {"review": {"rounds": 1, "passed": True}, "qa": {"rounds": 1, "passed": True}}
        building = state({})
        building["milestones"][0]["status"] = "waiting"
        building["questions"] = [{"file": "loc/inbox/009-U-question-separator.md", "ask": "Which separator?"}]
        self.assertEqual(self.run_check(building)[1]["problems"], [])
        for phase in ("review", "qa", "journal", "done"):
            data = self.finished(phase, gates)
            data["milestones"][0]["status"] = "waiting"
            self.assertIn("still wait for an answer: ['M1']", "\n".join(self.run_check(data, PLAN)[1]["problems"]), phase)

    def test_a_plan_closes_only_without_questions(self):
        gates = {"review": {"rounds": 1, "passed": True}, "qa": {"rounds": 1, "passed": True}}
        question = [{"file": "loc/inbox/009-U-question-separator.md", "ask": "Which separator?"}]
        rel = "loc/state/007-findings.md"
        gates["review"]["findings"] = rel
        files = {rel: finding("closed", "enough — nobody sends that")}
        for phase in ("journal", "done"):
            data = self.finished(phase, gates)
            self.assertEqual(self.run_check({**data, "started_by": "user"}, PLAN, (rel,), files)[1]["problems"], [], phase)
            self.assertEqual(self.run_check({**data, "questions": question}, PLAN, (rel,), files)[1]["problems"], [], "an older run may")
            for more, problem in (({"questions": question}, "never closes while a question of it waits"),
                                  ({"waits_for_plan": "loc/inbox/006-plan-other.md"}, "waits for another plan")):
                found = self.run_check({**data, "started_by": "director", **more}, PLAN, (rel,), files)[1]["problems"]
                self.assertIn(problem, "\n".join(found), phase)
        for more, problem in (({"started_by": "me"}, "started_by: expected"),
                              ({"waits_for_plan": "loc/inbox/007-plan-powitania.md"}, "waits_for_plan: expected the other plan")):
            self.assertIn(problem, "\n".join(self.run_check({**state({}), **more})[1]["problems"]))

    def test_a_challenged_decision_may_wait_for_the_user(self):
        rel = "loc/state/007-findings.md"
        gates = {"review": {"rounds": 1, "passed": True, "findings": rel}}
        data = self.finished("review", gates)
        data["questions"] = [{"file": "loc/inbox/009-U-question-separator.md", "ask": "Which separator?"}]
        waits = finding("waiting for question", "challenges D-01 — costs more than it gives",
                        "**Question:** loc/inbox/009-U-question-separator.md\n")
        files = {rel: waits, "loc/inbox/009-U-question-separator.md": COMPLETE_QUESTION}
        self.assertEqual(self.run_check(data, PLAN, tuple(files), files)[1]["problems"], [])
        closing = {**self.finished("journal", {**gates, "qa": {"rounds": 1, "passed": True}}),
                   "questions": data["questions"], "started_by": "user"}
        self.assertIn("its question has no applied answer",
                      "\n".join(self.run_check(closing, PLAN, tuple(files), files)[1]["problems"]))

    def waiting_check(self, phase: str, listed: bool = True, body: str = COMPLETE_QUESTION,
                      folder: str = "loc/inbox", question: str = "loc/inbox/009-U-question-separator.md") -> str:
        """The problems of a run with one finding that waits for a question, whose file holds `body`."""
        rel = "loc/state/007/findings.json"
        item = {"id": "F1", "where": "export.py:4", "what": "no separator", "status": "waiting for question"}
        if question:
            item["question"] = question
        data = self.finished(phase, {"review": {"rounds": 1, "passed": True, "findings": rel},
                                     "qa": {"rounds": 1, "passed": False}})
        if listed:
            data["questions"] = [{"file": "loc/inbox/009-U-question-separator.md", "ask": "Which separator?"}]
        files = {rel: json.dumps([item])}
        if body:
            files[f"{folder}/009-U-question-separator.md"] = body
        code, out = self.run_check(data, PLAN, tuple(files), files)
        self.assertEqual(code, 1 if out["problems"] else 0)
        return "\n".join(out["problems"])

    def test_a_finding_may_wait_for_a_question_with_a_complete_file(self):  # 035 B-12, PRD 4.4.16
        for phase in ("journal", "done"):
            self.assertEqual(self.waiting_check(phase), "", phase)
            self.assertIn("F1: waiting for question needs 'question'", self.waiting_check(phase, question=""))
            self.assertIn("not in 'questions'", self.waiting_check(phase, listed=False))
            self.assertIn("does not exist", self.waiting_check(phase, body=""))
            incomplete = COMPLETE_QUESTION.replace("**Next action:** set the separator in `export.py:4` and test it\n", "")
            self.assertIn("Next action", self.waiting_check(phase, body=incomplete))
            other_plan = COMPLETE_QUESTION.replace("007-plan-powitania", "006-plan-other")
            self.assertIn("**Source:** does not name plan 007", self.waiting_check(phase, body=other_plan))
            self.assertIn("expected loc/inbox/NNN-[U-]question", self.waiting_check(
                phase, question="loc/inbox/008-U-user-plan-007.md"))
        # Before the end the question may still be written.
        self.assertEqual(self.waiting_check("qa", listed=False, body=""), "")

    def test_an_answered_question_no_longer_has_to_be_listed(self):  # loc-orchestrate §4 takes it out of `questions`
        answered = COMPLETE_QUESTION.split("## Resolution")[0] + "## Resolution\nA, 2026-12-31.\n"
        self.assertEqual(self.waiting_check("done", listed=False, body=answered), "")
        self.assertEqual(self.waiting_check("done", listed=False, body=answered, folder="loc/inbox/done"), "")

    def markdown_check(self, phase: str, text: str, **more) -> str:
        """The problems of a run whose findings are in the Markdown file, `more` added to its state."""
        rel = "loc/state/007-findings.md"
        data = self.finished(phase, {"review": {"rounds": 1, "passed": True, "findings": rel},
                                     "qa": {"rounds": 1, "passed": True}})
        data.update(more)
        code, out = self.run_check(data, PLAN, (rel,), {rel: text})
        self.assertEqual(code, 1 if out["problems"] else 0)
        return "\n".join(out["problems"])

    BLIND = {"independent_tests_saved": {"at": "2026-01-01 10:00:00", "tests": ["tests/test_app.py"]},
             "first_reads": {"loc/state/007-findings.md": "2026-01-01 10:01:00"}}

    def test_the_findings_file_keeps_every_verdict_source_and_evidence(self):  # 035 B-13, PRD 4.4.2
        fixed = finding(status="tested", more="**Test:** test_app.py::test_hi\n**Requirement:** AC-01\n**Result:** Ran 1 test, OK\n")
        self.assertEqual(self.markdown_check("done", fixed, **self.BLIND), "")
        self.assertEqual(self.markdown_check("done", "# 007 — Findings\n\nNone.\n"), "")
        for verdict in ("enough — only a comment", "challenges D-02 — one URL is not enough"):
            self.assertEqual(self.markdown_check("done", finding(status="closed", verdict=verdict)), "", verdict)
        for field in ("Verdict", "Where", "What", "Source", "Evidence"):
            text = "\n".join(line for line in finding().splitlines() if not line.startswith(f"**{field}:**"))
            self.assertIn(f"F1: needs '{field.lower()}'", self.markdown_check("qa", text), field)
        for text, problem in ((finding(verdict="maybe"), "verdict 'maybe'"),
                              (finding(verdict="enough — a comment", status="open"), "is `closed`"),
                              (finding(status="closed"), "the judge's `fix` is never `closed`"),
                              (finding() + "\n" + finding().split("\n\n", 1)[1], "F1 is there twice"),
                              (finding(more="**Colour:** red\n"), "unknown field 'Colour'"),
                              (finding(more="**Where:** b.py:9\n"), "'where' is there twice"),
                              (finding().replace("## F1\n", "## F1\nwrong greeting\n"), "belongs to no field"),
                              ("# 007 — Findings\n", "write `None.`")):
            self.assertIn(problem, self.markdown_check("qa", text))
        self.assertIn("F1: still open", self.markdown_check("journal", finding(), **self.BLIND))

    def test_no_finding_is_worked_on_before_the_independent_tests_are_saved(self):  # 035 B-13, PRD 4.4.3
        named = finding(more="**Test:** test_app.py::test_hi\n")  # validated, its fix still to come
        for text in (named, finding(status="tested", more="**Test:** test_app.py::test_hi\n"),
                     finding(status="untested", more="**Note:** a race\n")):
            self.assertIn("independent_tests_saved", self.markdown_check("qa", text))
            self.assertIn("first_reads", self.markdown_check(
                "qa", text, independent_tests_saved=self.BLIND["independent_tests_saved"]))
            self.assertEqual(self.markdown_check("qa", text, **self.BLIND), "")
        self.assertEqual(self.markdown_check("qa", finding()), "")
        early = {**self.BLIND, "first_reads": {"loc/inbox/done/003-review-x.md": "2026-01-01 09:59:59"}}
        self.assertIn("read before the independent tests were saved", self.markdown_check("qa", finding(), **early))
        self.assertIn("read before the independent tests were saved",
                      self.markdown_check("qa", finding(), first_reads=self.BLIND["first_reads"]))
        self.assertIn("independent_tests_saved: expected", self.markdown_check("qa", finding(), independent_tests_saved=True))

    def test_a_malformed_findings_file_is_refused(self):  # 033 B-70
        good = {"id": "F1", "where": "app.py:3", "what": "x", "status": "open"}
        self.assertIn("F1 is there twice", self.findings_check("qa", [good, good]))
        self.assertIn("each a text", self.findings_check("qa", [{"id": "F1"}]))
        self.assertIn("status 'fixed'", self.findings_check("qa", [{**good, "status": "fixed"}]))
        self.assertIn("expected a list", self.findings_check("qa", {}))
        self.assertIn("cannot be read", self.findings_check("qa", "{"))
        self.assertIn("this plan's number",
                      self.findings_check("qa", [], review={"findings": "loc/state/008/findings.json"}))

    def test_a_review_without_a_findings_file_is_refused_only_in_the_new_flow(self):  # 033 B-70
        for phase in ("qa", "journal"):
            self.assertIn("name the findings file", self.findings_check(phase, [], review={"findings": None}))
            # A review cut and started again counts two rounds: still the new flow.
            self.assertIn("name the findings file",
                          self.findings_check(phase, [], review={"findings": None, "rounds": 2}))
            # An older run cut in the middle of its rounds: its unfixed findings are in no file yet.
            self.assertIn("name the findings file", self.findings_check(
                phase, [], review={"findings": None, "rounds": 3, "passed": False, "review_from": "a" * 40}))
        # An older run that ended its review, and a run with nothing to review.
        for old in ({"rounds": 2, "review_from": "a" * 40}, {"rounds": 0}):
            self.assertEqual(self.findings_check("journal", [], review={"findings": None, **old}), "")
        self.assertEqual(self.findings_check("done", [], review={"findings": None}), "")

    def test_qa_phase_is_valid(self):
        code, out = self.run_check({**state({"qa": {"rounds": 1, "passed": False, "stuck": None}}), "phase": "qa"})
        self.assertEqual(code, 0, out)

    def test_journal_needs_the_qa_step(self):
        # Every plan ends in the QA step: it holds the tests and the final review (B-23).
        for plan in (PLAN, "**Status:** done 2026-10-16\n\n## Milestones\n\n### M1 — opis\n"
                           "**No tests:** documents only\n**Proof:** `grep x` → `1`\n"):
            code, out = self.run_check(self.finished("journal", {}), plan)
            self.assertEqual(code, 1)
            self.assertIn("gates.qa: journal and done need a QA step that passed or went stuck", out["problems"])

    def test_journal_after_passed_qa_is_valid(self):
        code, out = self.run_check(self.finished("journal", {"qa": {"rounds": 2, "passed": True, "stuck": None}}), PLAN)
        self.assertEqual(code, 0, out)

    def test_stuck_qa_names_its_stuck_file_and_needs_triage(self):
        stuck = "loc/inbox/008-stuck-x.md"
        data = self.finished("journal", {"qa": {"rounds": 3, "passed": False, "stuck": "plan"}})
        code, out = self.run_check(data, PLAN)
        self.assertEqual(code, 1)
        self.assertIn("a stuck file for qa", "\n".join(out["problems"]))
        data["gates"]["qa"]["stuck"] = stuck
        code, out = self.run_check(data, PLAN, files=(stuck,))
        self.assertEqual(code, 1)
        self.assertIn("gates.qa.triage", "\n".join(out["problems"]))
        for verdict in ("ask", "plan", "let go", "search"):
            data["gates"]["qa"]["triage"] = [verdict]
            code, out = self.run_check(data, PLAN, files=(stuck,), contents={stuck: COMPLETE_STUCK})
            self.assertEqual(code, 0, (verdict, out))

    def test_qa_triage(self):
        stuck = "loc/inbox/008-stuck-x.md"

        def check(gate: dict, phase: str = "qa", name: str = "qa") -> tuple:
            data = self.finished(phase, {})
            data["gates"][name] = gate
            return self.run_check(data, PLAN, files=(stuck,), contents={stuck: COMPLETE_STUCK})

        for rounds in (4, 5, 6):
            code, out = check({"rounds": rounds, "passed": False, "stuck": stuck, "triage": ["retry"]})
            self.assertEqual(code, 0, (rounds, out))
        code, out = check({"rounds": 6, "passed": False, "stuck": stuck, "triage": ["retry", "ask"]}, "journal")
        self.assertEqual(code, 0, out)
        for gate, phase, name in (
                ({"rounds": 7, "passed": False, "stuck": stuck, "triage": ["retry"]}, "qa", "qa"),
                ({"rounds": 4, "passed": False, "stuck": stuck}, "qa", "qa"),
                ({"rounds": 3, "passed": False, "stuck": stuck, "triage": ["retry", "retry"]}, "qa", "qa"),
                ({"rounds": 3, "passed": False, "stuck": stuck, "triage": ["later"]}, "qa", "qa"),
                ({"rounds": 3, "passed": False, "stuck": "plan", "triage": ["ask"]}, "qa", "M1/proof"),
                ({"rounds": 4, "passed": False, "stuck": stuck, "triage": ["retry"]}, "journal", "qa")):
            code, out = check(gate, phase, name)
            self.assertEqual(code, 1, (gate, phase, name, out))
        code, out = check({"rounds": 5, "passed": True, "stuck": stuck, "triage": ["retry"]}, "journal")
        self.assertEqual(code, 0, out)

    def test_verdicts_only_in_the_qa_gate(self):
        counts = {"confirmed": 1, "needs_validation": 0, "rejected": 2}
        code, out = self.run_check(self.finished("qa", {"qa": {"rounds": 1, "passed": False, "stuck": None,
                                                              "verdicts": counts}}), PLAN)
        self.assertEqual(code, 0, out)
        for bad in ({"confirmed": 1}, {**counts, "rejected": -1}, {**counts, "maybe": 1}, {**counts, "confirmed": True}, [1, 0, 0]):
            code, out = self.run_check(self.finished("qa", {"qa": {"rounds": 1, "passed": False, "stuck": None, "verdicts": bad}}), PLAN)
            self.assertEqual(code, 1, bad)
            self.assertIn("gates.qa.verdicts", "\n".join(out["problems"]), bad)
        data = self.finished("qa", {})
        data["gates"]["M1/proof"]["verdicts"] = counts
        code, out = self.run_check(data, PLAN)
        self.assertIn("gates.M1/proof.verdicts: only the review and qa gates have them", out["problems"])

    def test_done_needs_the_plan_closed(self):
        data = self.finished("done", {"qa": {"rounds": 1, "passed": True, "stuck": None}})
        for status, expected in (("open", 1), ("open — QA failed", 0), ("done 2026-10-16", 0)):
            plan = PLAN.replace("done 2026-10-16", status, 1)
            code, out = self.run_check(data, plan)
            self.assertEqual(code, expected, (status, out))

    def test_done_needs_the_commit(self):
        data = self.finished("done", {"qa": {"rounds": 1, "passed": True, "stuck": None}})
        for commit, expected in ((None, 1), ("", 1), ("skipped: ", 1), ("0123abc", 0), ("none", 0),
                                 ("skipped: CLAUDE.md: the user commits", 0),
                                 ("failed: ", 1), ("failed", 1), ("failed: one\ntwo", 1),
                                 ("failed: the pre-commit hook refused it", 0)):  # 035 B-12
            if commit is None:
                data.pop("commit", None)
            else:
                data["commit"] = commit
            code, out = self.run_check(data, PLAN)
            self.assertEqual(code, expected, (commit, out))
            if expected:
                self.assertIn("commit: phase done", "\n".join(out["problems"]))

    def with_notes(self, *lines: str) -> str:
        return PLAN + "\n## Review notes\n" + "\n".join(lines) + "\n\n## Resolution\n"

    def test_review_notes_in_the_plan_are_valid(self):
        plan = self.with_notes(
            "- suggestion (qa): `app.py:3` — komentarz nad złą stałą",
            "",
            "- unrealistic (qa): `app.py:5` — encja `&#51;` w raporcie. "
            "Who produces it: raport pisze model bez encji")
        code, out = self.run_check(self.finished("done", {"qa": {"rounds": 1, "passed": True, "stuck": None}}), plan)
        self.assertEqual(code, 0, out)

    def test_unrealistic_note_needs_who_produces_the_input(self):
        gates = {"qa": {"rounds": 1, "passed": True, "stuck": None}}
        for note in ("- unrealistic (final-review): `app.py:5` — encja `&#51;` w raporcie",
                     "- unrealistic (final-review): `app.py:5` — encja. Who produces it: nikt"):
            code, out = self.run_check(self.finished("done", gates), self.with_notes(note))
            self.assertEqual(code, 1, note)
            self.assertIn("Who produces it", "\n".join(out["problems"]))

    def test_notes_of_older_runs_are_valid(self):
        plan = self.with_notes("- non-blocking (final-review): `sync.py:52` — ponowienie po timeoucie loguje błąd dwa razy",
                               "- suggestion (M1 code-review): `app.py:3` — komentarz")
        code, out = self.run_check(self.finished("done", {"qa": {"rounds": 1, "passed": True, "stuck": None}}), plan)
        self.assertEqual(code, 0, out)

    def test_enough_note_is_valid(self):
        plan = self.with_notes(
            "- enough (qa): `app.py:7` — „Rano, około siódmej” daje 08:00 przybliżoną. "
            "Reason: pora dnia ta sama, cel to schematy")
        code, out = self.run_check(self.finished("done", {"qa": {"rounds": 1, "passed": True, "stuck": None}}), plan)
        self.assertEqual(code, 0, out)

    def test_notes_judged_at_planning_are_valid(self):
        plan = self.with_notes(
            "- enough (planning): 012 #3 `parse.py:41` — „koło piątej” daje 17:00 przybliżoną. "
            "Reason: pora dnia ta sama, godzina oznaczona jako przybliżona\n"
            "- suggestion (planning): 012 #6 `app.py:98` — stała powtarza listę z text.py\n"
            "- enough (planning): 014 #3 — model dopisał nad listą własny nagłówek. "
            "Reason: kosmetyka, treść listy poprawna [plan Goal]")
        code, out = self.run_check(self.finished("done", {"qa": {"rounds": 1, "passed": True, "stuck": None}}), plan)
        self.assertEqual(code, 0, out)

    def test_let_go_note_from_triage_is_valid(self):
        # stuck.md: the architect's "let go" verdict writes its open points as review notes.
        plan = self.with_notes("- let go (architect): `app.py:9` — retry loop on timeout — the goal needs no retry")
        code, out = self.run_check(self.finished("done", {"qa": {"rounds": 1, "passed": True, "stuck": None}}), plan)
        self.assertEqual(code, 0, out)

    def test_enough_note_needs_a_reason(self):
        gates = {"qa": {"rounds": 1, "passed": True, "stuck": None}}
        for note in ("- enough (M1 code-review): `app.py:7` — godzina przybliżona",
                     "- enough (final-review): `app.py:7` — godzina. Reason: nieistotne"):
            code, out = self.run_check(self.finished("done", gates), self.with_notes(note))
            self.assertEqual(code, 1, note)
            self.assertIn("Reason", "\n".join(out["problems"]))

    def test_review_notes_accept_only_suggestion_and_unrealistic(self):
        gates = {"qa": {"rounds": 1, "passed": True, "stuck": None}}
        for note in ("- blocking (qa): `app.py:3` — zły wynik",
                     "- suggestion (M2 proof): `app.py:3` — komentarz",
                     "Luźny tekst bez kategorii"):
            code, out = self.run_check(self.finished("done", gates), self.with_notes(note))
            self.assertEqual(code, 1, note)
            self.assertIn("Review notes", "\n".join(out["problems"]))

    def test_non_u_user_file_is_accepted_in_left(self):
        left = "loc/inbox/008-user-plan-007-powitania.md"
        complete = (
            "# 008 — Plan 007: for you\n\n"
            "**Type:** user\n"
            "**Source:** loc/inbox/done/007-plan-powitania.md\n\n"
            "## Errors\n"
            "- `app.py:4` — drops the last row; suggest: check the loop bound\n\n"
            "## To look at\n\n"
            "## Resolution\nAnswered.\n"
        )
        gates = {"review": {"rounds": 6, "passed": False, "left": left},
                 "qa": {"rounds": 1, "passed": True}}
        code, out = self.run_check(self.finished("done", gates), PLAN, (left,), {left: complete})
        self.assertEqual(code, 0, out)

    def test_incomplete_active_handoff_blocks_closing(self):
        left_u = "loc/inbox/008-U-user-plan-007-powitania.md"
        left_non_u = "loc/inbox/008-user-plan-007-powitania.md"
        stuck = "loc/inbox/008-stuck-plan-007-powitania.md"
        empty_user = (ROOT / "templates" / "loc" / "inbox" / "user.md").read_text(encoding="utf-8")
        incomplete_user = (
            "# 008 — Plan 007: for you\n\n"
            "**Type:** user\n"
            "**Source:** loc/inbox/done/007-plan-powitania.md\n\n"
            "## Errors\n"
            "- `app.py:4` — drops the last row\n"
        )
        incomplete_stuck = (
            "# 008 — Plan 007: left after round 6\n\n"
            "**Type:** stuck\n"
            "**Source:** loc/inbox/done/007-plan-powitania.md\n\n"
            "## Left after round 6\n\n"
            "### What remains\n\n"
        )
        for path, body, expected in (
            (left_u, empty_user, "Source"),
            (left_u, incomplete_user, "suggest:"),
            (left_non_u, incomplete_user, "suggest:"),
            (stuck, incomplete_stuck, "What remains"),
        ):
            for phase in ("journal", "done"):
                gates = {"review": {"rounds": 6, "passed": False, "left": path},
                         "qa": {"rounds": 1, "passed": True}}
                code, out = self.run_check(self.finished(phase, gates), PLAN, (path,), {path: body})
                self.assertEqual(code, 1, (phase, path, out))
                self.assertIn(expected, "\n".join(out["problems"]), (phase, path, out))

    def test_historical_done_handoff_is_not_revalidated_on_close(self):
        done_left = "loc/inbox/done/008-U-user-plan-007-powitania.md"
        gates = {"review": {"rounds": 6, "passed": False, "left": done_left},
                 "qa": {"rounds": 1, "passed": True}}
        code, out = self.run_check(
            self.finished("done", gates),
            PLAN,
            (done_left,),
            {done_left: "# 008 — historical record without suggest\n"},
        )
        self.assertEqual(code, 0, out)

    def test_answered_question_and_user_in_paused_state_and_deviations(self):
        for rel in (
            "loc/inbox/009-question-cache.md",
            "loc/inbox/009-U-question-cache.md",
            "loc/inbox/009-user-plan-007-cache.md",
            "loc/inbox/009-U-user-plan-007-cache.md",
        ):
            paused = {**state({}), "questions": [{"file": rel, "ask": "Which cache?"}],
                      "deviations": [{"milestone": "M1", "rule": 4, "note": "cache", "question": rel}]}
            code, out = self.run_check(paused)
            self.assertEqual(code, 0, (rel, out))
        for bad in (
            [{"file": "loc/inbox/done/009-question-cache.md", "ask": "Which cache?"}],
            [{"file": "loc/inbox/009-deferred-cache.md", "ask": "Which cache?"}],
            [{"file": "loc/inbox/009-question-cache.md", "ask": ""}],
            [{}],
            [{"file": "", "ask": ""}],
        ):
            paused = {**state({}), "questions": bad}
            code, out = self.run_check(paused)
            self.assertEqual(code, 1, (bad, out))
            self.assertTrue(any(p.startswith("questions:") for p in out["problems"]), (bad, out))

    def test_no_empty_questions_entries_after_consumption(self):
        for questions in ([], None, [{"file": "loc/inbox/008-U-checks.html", "ask": "Rate M2"}]):
            code, out = self.run_check({**state({}), "questions": questions})
            self.assertEqual(code, 0, (questions, out))
        for bad in ([{"file": "loc/inbox/009-question-cache.md"}], [{"ask": "only ask"}]):
            code, out = self.run_check({**state({}), "questions": bad})
            self.assertEqual(code, 1, (bad, out))
            self.assertTrue(any(p.startswith("questions:") for p in out["problems"]), (bad, out))

    def test_falsy_non_list_questions_are_rejected(self):
        for bad in ({}, "", False, 0):
            code, out = self.run_check({**state({}), "questions": bad})
            self.assertEqual(code, 1, (bad, out))
            self.assertIn("questions: expected a list", out["problems"], (bad, out))

    def test_left_and_stuck_existence_match_exact_handoff_kind(self):
        left = "loc/inbox/008-U-user-plan-007-powitania.md"
        wrong_kind = "loc/inbox/008-deferred-other.md"
        gates = {"review": {"rounds": 6, "passed": False, "left": left},
                 "qa": {"rounds": 1, "passed": True}}
        code, out = self.run_check(self.finished("done", gates), PLAN, (wrong_kind,), {wrong_kind: COMPLETE_USER})
        self.assertEqual(code, 1, out)
        self.assertTrue(any("does not exist" in p for p in out["problems"]), out)

        stuck = "loc/inbox/008-stuck-plan-007-powitania.md"
        wrong_stuck = "loc/inbox/008-plan-not-stuck-x.md"
        old_gates = {"qa": {"rounds": 3, "passed": False, "stuck": stuck, "triage": ["plan"]}}
        code, out = self.run_check(self.finished("journal", old_gates), PLAN, (wrong_stuck,), {wrong_stuck: COMPLETE_STUCK})
        self.assertEqual(code, 1, out)
        self.assertTrue(any("does not exist" in p for p in out["problems"]), out)


class JudgeReportTest(unittest.TestCase):
    def test_round_message_lists_enough_findings(self):
        text = (ROOT / "skills" / "loc-orchestrate" / "references" / "gates.md").read_text(encoding="utf-8")
        self.assertIn("each `enough` with the judge's reason in one sentence", text)


if __name__ == "__main__":
    unittest.main()
