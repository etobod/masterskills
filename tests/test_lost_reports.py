"""The one procedure for a lost agent report: attempts 1-3, 4-6 with the architect, never a 7th or a replacement."""

import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = ROOT / "tmp" / "scratch" / "tests"
sys.path.insert(0, str(ROOT / "scripts"))
import check_state  # noqa: E402
import lost_report  # noqa: E402
WHOLE = "Findings: 2\n\n- `a.py:1` one\n- `a.py:2` two\n\nEnd of report.\n"
SHORT = "Findings: 2\n\n- `a.py:1` one\n\nEnd of report.\n"
CUT = "Findings: 2\n\n- `a.py:1` one\n- `a.py:2` tw"


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class LostReportCase(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, self.project, True)
        (self.project / "loc" / "state").mkdir(parents=True)
        (self.project / "loc" / "tmp").mkdir()
        self.store = "loc/state/plan-007.md"

    def run_script(self, *args) -> tuple:
        """The script's `main` in this process: a new Python for each of the many attempts would be slow."""
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["lost_report.py", "--project", str(self.project), *args]), \
                contextlib.redirect_stdout(out):
            code = lost_report.main()
        return code, json.loads(out.getvalue())

    def report(self, text: str = "", agent: str = "a1", role: str = "rubber-duck", task: str = "gate round 1",
               *extra) -> dict:
        path = self.project / "loc" / "tmp" / "report.md"
        path.write_text(text, encoding="utf-8")
        return self.run_script("report", "--store", self.store, "--task", task, "--role", role, "--agent", agent,
                               "--report", str(path), *extra)[1]

    def ruling(self, *args, task: str = "gate round 1") -> dict:
        return self.run_script("ruling", "--store", self.store, "--task", task, *args)[1]

    def lose(self, times: int, **given) -> dict:
        """The first report and the retries after it, all lost, with `continue` where the architect is due."""
        out = {}
        for _ in range(times):
            out = self.report("", **given)
            if out["next"] == "assess":
                out = self.ruling("--continue", "send only the findings", task=given.get("task", "gate round 1"))
        return out


class ClassifyTest(LostReportCase):
    def test_what_is_lost(self):
        cases = (("empty", "", (), "empty"), ("blank", " \n\n", (), "empty"), ("cut", CUT, (), "End of report."),
                 ("short", SHORT, (), "1 of 2"), ("judge", WHOLE, ("--given", "3"), "2 of 3"))
        for name, text, extra, cause in cases:
            with self.subTest(name):
                out = self.report(text, "a1", "judge", name, *extra)
                self.assertEqual(out["next"], "retry_same")
                self.assertEqual(out["attempt"], 1)
                self.assertIn(cause, out["cause"])

    def test_what_is_whole_leaves_no_record(self):
        for name, text, extra in (("reviewer", WHOLE, ()), ("judge", WHOLE, ("--given", "2")),
                                  ("nothing found", "Findings: 0\nNo findings.\n\nEnd of report.", ()),
                                  ("no count", "Status: done\n\nEnd of report.\n", ()),
                                  ("numbered", "Findings: 1\n1. fix — x\n   - detail\nEnd of report.", ()),
                                  ("counted by the caller", "Findings: 2\nOne, and two.\nEnd of report.", ("--held", "2"))):
            with self.subTest(name):
                self.assertEqual(self.report(text, "a1", "judge", name, *extra)["next"], "done")
        self.assertFalse((self.project / self.store).exists())

    def test_the_end_line_ends_the_report(self):
        self.assertEqual(self.report("Say `End of report.` last.\nStill working")["next"], "retry_same")


class AttemptsTest(LostReportCase):
    def test_a_whole_report_stops_at_once(self):
        for losses, attempt in ((3, 3), (4, 4), (6, 6)):
            with self.subTest(attempt=attempt):
                task = f"round {attempt}"
                self.lose(losses, task=task)
                out = self.report(WHOLE, task=task)
                self.assertEqual((out["next"], out["attempt"]), ("done", attempt))

    def test_the_architect_comes_before_each_of_4_to_6(self):
        self.assertEqual(self.lose(3)["next"], "retry_same")
        for attempt in (4, 5, 6):
            out = self.report("")
            self.assertEqual((out["next"], out["attempt"]), ("assess", attempt))
            # Asked again without the assessment: refused, the count stays.
            refused = self.report("")
            self.assertIn("architect", refused["error"])
            out = self.ruling("--continue", "one finding per line")
            self.assertEqual((out["next"], out["attempt"]), ("retry_same", attempt))
            self.assertIn("one finding per line", out["next_action"])
        out = self.report("")
        self.assertEqual(out["next"], "failed_round")
        # No seventh: the round stays failed, whatever comes.
        self.assertEqual(self.report("")["next"], "failed_round")
        self.assertIn("error", self.ruling("--continue", "again"))

    def test_stuck_ends_early(self):
        self.lose(3)
        self.report("")
        out = self.ruling("--stuck", "the model cuts every answer")
        self.assertEqual((out["next"], out["attempt"]), ("failed_round", 3))
        self.assertIn("the model cuts every answer", out["summary"])

    def test_a_ruling_needs_its_reason(self):
        self.lose(3)
        self.report("")
        self.assertIn("needs its reason", self.ruling("--continue", " ").get("error", ""))
        self.assertIn("error", self.report(""), "attempt 4 still waits for it")

    def test_no_ruling_before_it_is_due(self):
        self.report("")
        self.assertIn("error", self.ruling("--continue", "x"))

    def test_a_lost_architect_assesses_itself(self):
        out = self.lose(3, role="architect")
        self.assertEqual(out["next"], "retry_same")
        for attempt in (4, 5, 6):
            out = self.report("", role="architect")
            self.assertEqual((out["next"], out["attempt"]), ("retry_same", attempt))
            self.assertIn("assess", out["next_action"])
            self.assertIn("same", out["next_action"])
        self.assertEqual(self.report("", role="architect")["next"], "failed_round")

    def test_no_replacement_agent(self):
        self.lose(2)
        out = self.report(WHOLE, agent="a2")
        self.assertIn("a1", out["error"])
        self.assertEqual(self.report("")["attempt"], 3)

    def test_the_announced_count_is_kept(self):
        self.report(CUT)
        out = self.report("Findings: 1\n- `a.py:1` one\nEnd of report.")
        self.assertEqual(out["next"], "retry_same")
        self.assertIn("1 of 2", out["cause"])

    def test_an_agent_that_cannot_be_reached_is_an_attempt(self):
        out = self.run_script("report", "--store", self.store, "--task", "t", "--role", "judge", "--agent", "a1",
                              "--error", "SendMessage: no such agent")[1]
        self.assertEqual((out["next"], out["attempt"]), ("retry_same", 1))
        self.assertIn("no such agent", out["cause"])


class StoreTest(LostReportCase):
    def test_a_note_keeps_its_text_and_the_attempts(self):
        note = self.project / self.store
        note.write_text("# Planning note 007\n\n## Research\n- `a.py:3`\n", encoding="utf-8")
        self.lose(2)
        text = note.read_text(encoding="utf-8")
        self.assertIn("- `a.py:3`", text)
        note.write_text(text + "\n## Gate\nround 1\n", encoding="utf-8")
        out = self.report("")
        self.assertEqual(out["attempt"], 3)
        text = note.read_text(encoding="utf-8")
        self.assertEqual(text.count("## Lost reports"), 1)
        self.assertIn("## Gate\nround 1", text)
        shown = self.run_script("show", "--store", self.store)[1]["lost"][0]
        self.assertEqual([a["n"] for a in shown["attempts"]], [0, 1, 2])
        self.assertIn("a1", shown["next_action"])

    def test_a_state_file_keeps_its_keys(self):
        self.store = "loc/state/007.json"
        path = self.project / self.store
        path.write_text(json.dumps({"next_action": "Run the review"}), encoding="utf-8")
        self.lose(1)
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["next_action"], "Run the review")
        self.assertEqual(data["lost"][0]["agent"], "a1")

    def test_a_failed_series_opens_again_only_by_the_users_resume(self):
        self.lose(7)
        self.assertEqual(self.report("")["next"], "failed_round")
        out = self.report("", "a2", "rubber-duck", "gate round 1", "--resumed")
        self.assertEqual((out["next"], out["attempt"]), ("retry_same", 1))
        shown = self.run_script("show", "--store", self.store)[1]["lost"]
        self.assertEqual([r["status"] for r in shown], ["failed", "open"])

    def test_the_command_itself(self):
        base = [sys.executable, "-B", str(ROOT / "scripts" / "lost_report.py"), "--project", str(self.project)]
        run = subprocess.run([*base, "report", "--store", self.store, "--task", "zażółć", "--role", "judge", "--agent", "a1"],
                             capture_output=True, text=True, encoding="utf-8")
        self.assertEqual((run.returncode, json.loads(run.stdout)["next"]), (0, "retry_same"), run.stderr)
        run = subprocess.run([*base, "ruling", "--store", self.store, "--task", "zażółć", "--stuck", "x"],
                             capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(run.returncode, 1)
        self.assertIn("error", json.loads(run.stdout))

    def test_resumed_never_resets_an_open_series(self):
        self.lose(2)
        out = self.report("", "a1", "rubber-duck", "gate round 1", "--resumed")
        self.assertEqual(out["attempt"], 3)

    def test_it_writes_only_the_runs_memory(self):
        for store in ("loc/PRD.md", "../x.md", "loc/state/../PRD.md", "app.json", "loc/state/x.txt"):
            with self.subTest(store=store):
                self.store = store
                self.assertIn("loc/state/", self.report("")["error"])
        self.assertFalse((self.project / "loc" / "PRD.md").exists())

    def test_a_broken_store_is_never_overwritten(self):
        self.store = "loc/state/007.json"
        (self.project / self.store).write_text("{", encoding="utf-8")
        self.assertIn("error", self.report(""))
        self.assertEqual((self.project / self.store).read_text(encoding="utf-8"), "{")


    def test_a_note_left_with_nothing_else_goes_with_the_whole_report(self):
        # The planner deletes its note as its last step; a retry must not leave a new one behind.
        self.lose(2)
        self.assertEqual(self.report(WHOLE)["next"], "done")
        self.assertFalse((self.project / self.store).exists())
        (self.project / self.store).write_text("# Note\n", encoding="utf-8")
        self.lose(1)
        self.report(WHOLE)
        self.assertIn('"status": "done"', (self.project / self.store).read_text(encoding="utf-8"))

    def test_a_state_file_is_never_made_up(self):
        self.store = "loc/state/007.json"
        self.assertIn("loc/tmp/", self.report("")["error"])
        self.assertFalse((self.project / self.store).exists())

    def test_the_code_review_skill_has_no_end_line(self):
        out = self.report("a.py:3 wrong sign", "code-review", "code-review")
        self.assertEqual(out["next"], "done")
        out = self.report("", "code-review", "code-review")
        self.assertIn("same call", out["next_action"])
        self.assertNotIn("SendMessage", out["next_action"])


class StateHistoryTest(LostReportCase):
    """check_state.py reads the history the script wrote."""

    def problems(self, phase: str = "review", left: bool = False) -> list:
        data = json.loads((self.project / self.store).read_text(encoding="utf-8"))
        data["phase"] = phase
        data["gates"] = {"review": {"rounds": 1, "passed": not left, **({"left": "loc/inbox/008-U-user-x.md"} if left else {})}}
        found = []
        check_state.check_lost(data, found)
        return found

    def setUp(self):
        super().setUp()
        self.store = "loc/state/007.json"
        (self.project / self.store).write_text("{}", encoding="utf-8")

    def test_an_open_one_is_fine_until_the_end(self):
        self.lose(2)
        self.assertEqual(self.problems(), [])
        self.assertIn("rubber-duck", " ".join(self.problems("journal")))

    def test_a_failed_one_never_closes_as_passed(self):
        self.lose(7)
        self.assertEqual(self.problems(), [])
        self.assertTrue(self.problems("done"))
        self.assertEqual(self.problems("done", left=True), [])

    def test_the_orchestrators_own_loss_does_not_block_its_plan(self):
        self.lose(2, role="orchestrator")
        self.assertEqual(self.problems("done"), [])

    def test_a_history_changed_by_hand_is_refused(self):
        self.lose(5)
        path = self.project / self.store
        whole = json.loads(path.read_text(encoding="utf-8"))
        def broken(change):
            data = json.loads(json.dumps(whole))
            change(data["lost"][0])
            path.write_text(json.dumps(data), encoding="utf-8")
            return self.problems()
        self.assertEqual(broken(lambda r: None), [])
        for name, change in (("an error removed", lambda r: r["attempts"][1].pop("error")),
                             ("a ruling without guidance", lambda r: r["attempts"][3].update(ruling="continue:")),
                             ("open after stuck", lambda r: r["attempts"][-1].update(ruling="stuck: no use")),
                             ("an attempt removed", lambda r: r["attempts"].pop(1)),
                             ("no architect", lambda r: r["attempts"][3].pop("ruling")),
                             ("failed too early", lambda r: r.update(status="failed")),
                             ("a 7th", lambda r: r["attempts"].extend({"n": n, "error": "x", "ruling": "continue: y"} for n in (5, 6, 7))),
                             ("no next action", lambda r: r.pop("next_action"))):
            with self.subTest(name):
                self.assertTrue(broken(change))
        path.write_text(json.dumps({**whole, "lost": whole["lost"] * 2}), encoding="utf-8")
        self.assertIn("a second series", " ".join(self.problems()))


# Who starts an agent, where its attempts are kept, and what it never starts instead.
STARTERS = {
    "skills/loc-planning/SKILL.md": ("loc/state/plan-<key>.md", "never a second planner"),
    "skills/loc-orchestrate/SKILL.md": ("loc/state/<NNN>.json", "never start a second orchestrator"),
    "skills/loc-review/SKILL.md": ("loc/tmp/review-", "never a second reviewer"),
    "skills/loc-debug/SKILL.md": ("loc/inbox/<NNN>-quick-<slug>.md", "never a second debugger"),
    "skills/loc-diagram/SKILL.md": ("loc/tmp/diagram-", "never a second diagrammer"),
    "skills/loc-init/references/frame.md": ("loc/tmp/frame-lost.md", "never a second framer"),
}
WORKERS = {
    "agents/planner.md": "your note", "agents/orchestrator.md": "the state file", "agents/reviewer.md": "the run",
    "agents/debugger.md": "the quick", "agents/qa.md": "loc/state/<NNN>.json",
}


class EntryPointTest(unittest.TestCase):
    def test_every_starter_follows_the_one_procedure(self):
        for rel, (store, never) in STARTERS.items():
            with self.subTest(rel):
                line = next((l for l in read(rel).splitlines() if "ore rule 6a" in l), "")
                for part in ("lost_report.py", f"--store {store}", never, "`Status: stopped: technical — <summary>`", "no inbox file"):
                    self.assertIn(part, line)

    def test_a_starters_failed_round_stops_and_keeps_all(self):
        self.assertEqual(set(lost_report.STARTED), {
            "planner", "orchestrator", "reviewer", "debugger", "diagrammer", "framer"})
        for role in lost_report.STARTED:
            record = {"task": role, "role": role, "agent": "a1", "status": "open",
                      "attempts": [{"n": n, "error": "empty answer", "ruling": "continue: shorter"} for n in range(7)]}
            out = lost_report.answer(lost_report.settle(record))
            self.assertEqual(out["next"], "failed_round")
            for part in ("stopped: technical", "no inbox file", "no other agent", "--resumed"):
                self.assertIn(part, out["next_action"])

    def test_every_agent_with_workers_names_where_the_count_is_kept(self):
        for rel, store in WORKERS.items():
            with self.subTest(rel):
                line = next((l for l in read(rel).splitlines() if "ore rule 6a" in l), "")
                self.assertIn("lost_report.py", line)
                self.assertIn(store, line)

    def test_no_other_count_is_left(self):
        for folder in ("skills", "agents", "rules"):
            for path in (ROOT / folder).rglob("*.md"):
                for line in path.read_text(encoding="utf-8").splitlines():
                    if "lost" in line and "report" in line:
                        self.assertNotRegex(line, r"up to (3|three)", path.name)

    def test_the_count_survives_a_resume(self):
        self.assertIn("`lost`", read("skills/loc-orchestrate/references/state.md"))
        self.assertIn("## Lost reports", read("skills/loc-planning/references/plan.md"))
        self.assertIn("## Lost reports", read("agents/debugger.md"))


class FailedRoundTest(unittest.TestCase):
    """After 3+3 the round fails: handed on in full, never passed."""

    def test_a_plans_and_a_bugs_loss_goes_to_leftover(self):
        for rel in ("skills/loc-planning/references/plan.md", "skills/loc-orchestrate/references/qa.md",
                    "skills/loc-debug/references/debug.md", "skills/loc-qa/SKILL.md"):
            with self.subTest(rel):
                line = next((l for l in read(rel).splitlines() if "failed_round" in l), "")
                self.assertIn("leftover.py", line)
                self.assertIn("summary", line)

    def test_a_standalone_review_is_incomplete_not_clean(self):
        steps = read("skills/loc-review/references/review.md")
        for part in ("`Status: incomplete`", "## Missing coverage", "**Status:** incomplete", "also with no findings"):
            self.assertIn(part, steps)
        missing = steps.split("**Missing coverage.**", 1)[1].split("\n\n", 1)[0]
        for part in ("agent", "test", "directory", "batch", "covered", "attempts", "last error", "verdicts", "Next action"):
            self.assertIn(part, missing)
        self.assertIn("## Missing coverage", read("templates/loc/inbox/review.md"))
        self.assertIn("`Status: incomplete`", read("agents/reviewer.md"))
        skill = read("skills/loc-review/SKILL.md")
        self.assertIn("`Status: incomplete`", skill)
        self.assertIn("only the missing part", skill)


class ProcedureTextTest(unittest.TestCase):
    def test_the_rule_is_the_whole_procedure(self):
        rule = read("rules/core.md").split("6a. ", 1)[1].split("\n6b. ", 1)[0]
        for part in ("never clean", "same agent", "earlier attempts", "announced", "never a replacement",
                     "before each of 4–6 the `architect`", "`continue`", "`stuck`", "a lost architect assesses itself",
                     "fails the round", "never a 7th", "lost_report.py"):
            self.assertIn(part, rule)
        self.assertNotIn("up to 3", rule)

    def test_the_session_start_gives_the_command(self):
        self.assertIn("scripts/lost_report.py", read("hooks/session_start.py"))

    def test_the_architects_triage_covers_lost_reports(self):
        triage = read("agents/architect.md").split("## Triage", 1)[1].split("\n## ", 1)[0]
        for part in ("lost report", "Your own report was lost", "same report again"):
            self.assertIn(part, triage)


class DocumentationTest(unittest.TestCase):
    def test_the_readme_tells_the_same_procedure(self):
        text = read("README.md")
        self.assertNotIn("asked for again, up to three times", text)
        bullet = text.split("**No lost reports.**", 1)[1].split("\n", 1)[0]
        for part in ("same agent", "`architect`", "six", "incomplete"):
            self.assertIn(part, bullet)

    def test_the_readme_counts_the_rules(self):
        words = sum(len(path.read_text(encoding="utf-8").split()) for path in (ROOT / "rules").glob("*.md"))
        self.assertEqual(set(re.findall(r"(\d+) words of rules", read("README.md"))), {str(words)})


if __name__ == "__main__":
    unittest.main()
