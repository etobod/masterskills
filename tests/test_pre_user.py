"""pre_user.py: what would go to the user is first answered from the sources, then by the architect and the judge."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = ROOT / "tmp" / "scratch" / "tests"
STORE = "loc/state/plan-014.md"
MATTER = "Which separator does the export use?"
LOOKED = "export.py, CLAUDE.md, loc/PRD.md, the plan, brainstorm 014, answered questions"


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class StoreCase(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, self.project, True)
        (self.project / "loc" / "state").mkdir(parents=True)

    def run_script(self, *args, store: str = STORE) -> dict:
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "pre_user.py"), "--project",
                                 str(self.project), args[0], "--store", store, *args[1:]],
                                capture_output=True, text=True, encoding="utf-8", env=env)
        self.assertTrue(result.stdout.strip(), result.stderr[-600:])
        return {"code": result.returncode, **json.loads(result.stdout)}

    def step(self, command: str, *args, matter: str = MATTER) -> dict:
        data = self.run_script(command, "--matter", matter, *args)
        self.assertEqual(data["code"], 0, data)
        return data

    def refused(self, command: str, *args, matter: str = MATTER) -> str:
        before = self.stored()
        data = self.run_script(command, "--matter", matter, *args)
        self.assertEqual(data["code"], 1, data)
        self.assertEqual(self.stored(), before)
        return data["error"]

    def stored(self) -> str:
        path = self.project / STORE
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def opened(self, *args, matter: str = MATTER) -> dict:
        return self.step("open", "--looked", LOOKED, *args, matter=matter)

    def answered(self, answer: str = "a comma", matter: str = MATTER) -> dict:
        return self.step("architect", "--answer", answer, "--source", "export.py:12", matter=matter)


class PreUserTest(StoreCase):
    # ---- one matter

    def test_an_answer_in_the_sources_asks_nobody(self):
        data = self.step("found", "--answer", "a comma", "--source", "loc/PRD.md D-03")
        self.assertEqual(data["next"], "apply")
        self.assertIn("loc/PRD.md D-03", data["line"])
        self.assertIn("needs its source", self.refused("found", "--answer", "a comma", "--source", " ", matter="other"))

    def test_the_sources_come_before_the_architect(self):
        self.assertIn("look for the answer first", self.refused("open", "--looked", ""))
        self.assertIn("open", self.refused("architect", "--answer", "x", "--source", "y"))

    def test_both_agree_and_nobody_is_asked(self):
        self.assertEqual(self.opened()["next"], "architect")
        self.assertIn("architect first", self.refused("judge", "--agree", "Goal 1"))
        data = self.answered()
        self.assertEqual(data["next"], "judge")
        self.assertIn("a comma", data["next_action"])
        data = self.step("judge", "--agree", "contradicts nothing; Goal 1")
        self.assertEqual(data["next"], "apply")
        for part in (MATTER, "a comma", "export.py:12", "Goal 1"):
            self.assertIn(part, data["line"])
        self.assertIn("do not ask", data["next_action"])

    def test_an_objection_is_corrected_at_most_three_rounds(self):
        self.opened()
        for number in (1, 2):
            self.answered(f"answer {number}")
            data = self.step("judge", "--object", f"Limits say otherwise {number}")
            self.assertEqual((data["next"], data["round"]), ("architect", number + 1))
            self.assertIn(f"Limits say otherwise {number}", data["next_action"])
        self.answered("answer 3")
        data = self.step("judge", "--object", "still against Limits")
        self.assertEqual((data["next"], data["round"]), ("ask_user", 3))
        self.assertEqual(len(data["rounds"]), 3)
        self.assertIn("dependent work waits", data["next_action"])
        self.assertIn("over", self.refused("architect", "--answer", "x", "--source", "y"))

    def test_a_correction_can_end_in_agreement(self):
        self.opened()
        self.answered("a tab")
        self.step("judge", "--object", "D-03 says a comma")
        self.answered("a comma")
        self.assertEqual(self.step("judge", "--agree", "D-03")["next"], "apply")

    def test_a_reserved_decision_stays_the_users(self):
        self.opened("--reserved", "Goal")
        self.assertIn("only the user", self.refused("architect", "--answer", "x", "--source", "y"))
        self.assertIn("recommendation", self.refused("architect", "--ask", "changes the Goal"))
        self.assertEqual(self.step("architect", "--ask", "changes the Goal", "--recommend", "keep it")["next"], "judge")
        data = self.step("judge", "--agree", "needed, clear")
        self.assertEqual(data["next"], "ask_user")
        self.assertIn("keep it", data["next_action"])
        self.assertIn("Never apply the recommendation", data["next_action"])
        # An answer the user already gave needs no second question.
        self.opened("--reserved", "Pick", matter="Pick: the look")
        self.assertEqual(self.step("found", "--answer", "B", "--source", "question 017", matter="Pick: the look")["next"], "apply")

    def test_a_fact_goes_straight_to_the_user(self):
        data = self.step("fact", "--source", "`npm ci`: EACCES", matter="no right to write node_modules")
        self.assertEqual(data["next"], "tell_user")
        self.assertIn("evidence", self.refused("fact", "--source", "", matter="other"))

    def test_nothing_speaks_of_an_interim(self):
        for path in ("scripts/pre_user.py", "agents/judge.md", "agents/architect.md"):
            self.assertNotRegex(read(path), r"(?i)\binterim\b")

    # ---- the end of a stage

    def test_matters_nothing_waits_for_are_checked_together_once(self):
        self.assertEqual(self.opened("--when", "end")["next"], "wait_end")
        self.opened("--when", "end", matter="second")
        self.assertIn("end of this stage", self.refused("architect", "--answer", "x", "--source", "y"))
        data = self.run_script("package")
        self.assertEqual((data["code"], data["matters"]), (0, [MATTER, "second"]))
        self.assertEqual(data["next"], "architect")
        self.answered()
        self.answered(matter="second")
        self.assertEqual(self.step("judge", "--agree", "Goal 1", matter="second")["next"], "apply")
        self.assertEqual(self.run_script("package")["code"], 1)
        # Each stage of a plan has its own check: the milestones, the review, loc-qa, its supplement.
        self.assertEqual(self.opened("--when", "end", matter="third")["next"], "wait_end")
        data = self.run_script("package")
        self.assertEqual((data["code"], data["matters"]), (0, ["third"]))

    def test_a_test_or_a_screenshot_settles_a_look_first(self):
        self.assertIn("--no-test", self.refused("open", "--looked", LOOKED, "--kind", "look", matter="the colours"))
        self.opened("--kind", "look", "--no-test", "the feel on a phone", matter="the colours")
        self.assertEqual(self.step("architect", "--answer", "contrast passes", "--source", "ui_check.py --check",
                                   matter="the colours")["next"], "judge")
        self.assertEqual(self.step("judge", "--agree", "the run shows it", matter="the colours")["next"], "apply")

    def test_an_error_is_never_dropped(self):
        self.opened("--kind", "error", matter="`app.py:4` drops a row")
        self.assertIn("never dropped", self.refused("architect", "--answer", "not worth it", "--source", "y",
                                                    matter="`app.py:4` drops a row"))
        self.step("architect", "--ask", "real", "--recommend", "check the bound", matter="`app.py:4` drops a row")
        data = self.step("judge", "--agree", "real, not recorded", matter="`app.py:4` drops a row")
        self.assertEqual(data["next"], "record")
        self.assertIn("leftover.py", data["next_action"])

    # ---- the store

    def test_a_resume_goes_on_with_the_count(self):
        store = "loc/state/016.json"
        (self.project / store).write_text(json.dumps({"plan": "p", "lost": []}), encoding="utf-8")
        for command, *args in (["open", "--looked", LOOKED], ["architect", "--answer", "x", "--source", "y"],
                               ["judge", "--object", "no"]):
            self.assertEqual(self.run_script(command, "--matter", MATTER, *args, store=store)["code"], 0)
        shown = self.run_script("show", store=store)
        self.assertEqual(len(shown["pre_user"][0]["rounds"]), 1)
        self.assertIn("correct", shown["pre_user"][0]["next_action"].lower())
        self.assertEqual(json.loads((self.project / store).read_text(encoding="utf-8"))["plan"], "p")

    def test_a_note_keeps_its_other_sections(self):
        (self.project / STORE).write_text("# Note\n\n## Lost reports\n- {}\n\n## Research\n- a fact\n", encoding="utf-8")
        self.opened()
        self.opened(matter="second")
        for part in ("## Lost reports\n- {}", "## Research\n- a fact", "## Pre-user check"):
            self.assertEqual(self.stored().count(part), 1)

    def test_a_damaged_history_is_refused(self):
        (self.project / STORE).write_text('## Pre-user check\n- {"matter": "x"}\n', encoding="utf-8")
        self.assertIn("expected", self.refused("open", "--looked", LOOKED))
        self.assertEqual(self.run_script("show", store="notes.md")["code"], 1)

    def test_rounds_changed_by_hand_are_refused(self):
        self.opened()
        self.answered()
        whole = self.stored()
        head, record = whole.split("- {", 1)
        record = json.loads("{" + record.strip())
        answer = record["rounds"][0]
        for name, change in (("a 4th round", {"rounds": [{**answer, "object": "no"}] * 4}),
                             ("an objection removed", {"rounds": [answer, answer]}),
                             ("an error answered", {"kind": "error"}),
                             ("a changed fact without its parts", {"kind": "changed"})):
            with self.subTest(name):
                (self.project / STORE).write_text(f"{head}- {json.dumps({**record, **change})}\n", encoding="utf-8")
                self.assertEqual(self.run_script("show")["code"], 1)


FACT = {"--decision": "D-03, the user: \"the export goes through the DLL as A\"", "--was": "docs/dll.md:4 says A",
        "--now": "vendor/dll.h:12 requires D", "--wording": "the export goes through the DLL as D",
        "--why": "the DLL accepts nothing else", "--keeping": "every export fails"}


class ChangedFactTest(StoreCase):
    """PRD 1.2.2.3: a decision whose facts changed is asked at once, whole, and never worked around."""

    def changed(self, **other) -> list:
        return [part for pair in {**FACT, **{f"--{k}": v for k, v in other.items()}}.items() for part in pair]

    def test_it_is_asked_at_once_with_everything_the_user_needs(self):
        data = self.step("changed-fact", *self.changed())
        self.assertEqual(data["next"], "ask_user")
        for value in FACT.values():
            self.assertIn(value, "\n".join(data["context"]))
        self.assertIn("Never apply the recommendation", data["next_action"])
        self.assertIn("over", self.refused("architect", "--answer", "D", "--source", "vendor/dll.h:12"))
        self.assertIn("over", self.refused("judge", "--agree", "Goal"))

    def test_a_part_left_out_is_refused(self):
        for name in FACT:
            with self.subTest(name=name):
                self.assertIn(name, self.refused("changed-fact", *self.changed(**{name[2:]: " "})))

    def test_an_opinion_is_no_changed_fact(self):
        for name in ("was", "now"):
            with self.subTest(name=name):
                self.assertIn("challenges", self.refused("changed-fact", *self.changed(**{name: "another way is better"})))

    def test_the_decision_is_in_the_users_words(self):
        self.assertIn("words", self.refused("changed-fact", *self.changed(decision="D-03")))

    def test_every_stage_asks_and_waits(self):
        for path in ("skills/loc-planning/references/plan.md", "skills/loc-orchestrate/references/run.md",
                     "skills/loc-qa/SKILL.md", "skills/loc-review/references/review.md",
                     "skills/loc-debug/references/debug.md"):
            with self.subTest(path=path):
                self.assertIn("`pre_user.py changed-fact`", read(path))
        template = read("templates/loc/inbox/question.md")
        for part in ("changed fact", "source of both", "user's own words", "new wording", "if it stays"):
            self.assertIn(part, template)


class ProcedureTest(unittest.TestCase):
    def test_every_procedure_checks_before_it_asks(self):
        for path in ("rules/core.md", "skills/loc-planning/references/plan.md", "skills/loc-planning/references/prd.md",
                     "skills/loc-orchestrate/references/run.md", "skills/loc-orchestrate/references/qa.md",
                     "skills/loc-orchestrate/references/gates.md", "skills/loc-qa/SKILL.md",
                     "skills/loc-review/references/review.md", "skills/loc-debug/references/debug.md",
                     "skills/loc-init/references/frame.md"):
            with self.subTest(path=path):
                self.assertIn("pre_user.py", read(path))

    def test_the_agents_know_their_part(self):
        answer = read("agents/judge.md").split("## Mode: answer", 1)[1].split("\n## ", 1)[0]
        for part in ("**agree**", "**object**", "no reason to object", "`## Goal`", "clear and has a sensible recommendation"):
            self.assertIn(part, answer)
        decide = read("agents/architect.md").split("## Decide", 1)[1].split("\n## ", 1)[0]
        for part in ("Is each real", "fits what already exists", "The `judge` then checks your word", "at most 3 rounds"):
            self.assertIn(part, decide)

    def test_an_agreement_is_recorded_where_the_work_is(self):
        self.assertIn("`## Risks and decisions`", read("skills/loc-planning/references/plan.md").split("## 4.")[1].split("## 5.")[0])
        for path in ("skills/loc-review/references/review.md", "skills/loc-debug/references/debug.md"):
            self.assertRegex(read(path), r"(?s)pre_user\.py.{0,400}`line`", path)

    def test_the_run_checks_what_nothing_waits_for_once_at_its_end(self):
        self.assertRegex(read("skills/loc-orchestrate/references/qa.md"), r"pre_user\.py package")


if __name__ == "__main__":
    unittest.main()
