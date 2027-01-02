"""director_work.py: quick runs before standard work, what a question or a known error holds back, the end of a course."""

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "scripts")]
import director_work  # noqa: E402
import quick_debug  # noqa: E402
from test_director import course, section, stop_hook  # noqa: E402
from test_quick_debug import QuickCase  # noqa: E402

PRD = "# PRD — x\n\n## Goal\nGreet people.\n"
RECORD = """- failing test: tests/test_export.py::test_rows
  - test path: tests/test_export.py
  - signature: {signature}
  - related files: src/export.py
  - overlap scope: the CSV export
  - recommended next action: fix the loop
"""


class WorkCase(QuickCase):
    def setUp(self):
        super().setUp()
        self.write("loc/PRD.md", PRD)
        self.session("me")

    def session(self, name: str) -> None:
        patch = mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": name})
        patch.start()
        self.addCleanup(patch.stop)

    def running(self, *ids, error: str = None) -> None:
        patch = mock.patch.object(director_work, "sessions", lambda: (None if error else set(ids), error))
        patch.start()
        self.addCleanup(patch.stop)

    def quick_of(self, session: str) -> str:
        self.session(session)
        number = self.start()["quick"].split("/")[-1][:3]
        self.ok("item", "--quick", number, "--add", "the last row is missing")
        self.session("me")
        return number

    def status(self, *items) -> dict:
        return director_work.status(self.project, list(items))

    def file(self, name: str, source: str = "x", body: str = "") -> None:
        self.write(f"loc/inbox/{name}", f"# {name[:3]} — {'PRD: goal' if 'prd' in name else 'T'}\n\n**Status:** open\n"
                                        f"**Source:** {source}\n**Recommended by:** architect (Triage)\n\n{body}\n\n## Resolution\n")

    def plan(self, number: str, source: str = "x", work: str = "Build it.", context: str = "") -> None:
        self.write(f"loc/inbox/{number}-plan-1-easy-x.md", f"# {number} — T\n\n**Status:** open\n**Source:** {source}\n\n"
                   f"## Code context\n- {context}\n\n## Milestones\n\n### M1 — x\n{work}\n")


class QuickFirstTest(WorkCase):
    def test_a_quick_of_a_running_session_is_waited_for(self):
        self.quick_of("other")
        self.running("other", "me")
        found = self.status("plan 084")
        self.assertEqual((found["action"], found["quicks"][0]["status"]), ("wait", "active"))
        self.assertEqual(found["runnable"], [], "no standard work starts meanwhile")
        self.assertEqual(found["held"][0]["item"], "plan 084")

    def test_a_quick_whose_session_is_gone_is_resumed_first(self):
        self.quick_of("other")
        self.running("me")
        found = self.status("plan 084")
        self.assertEqual((found["action"], found["quicks"][0]["status"]), ("resume", "paused"))
        self.assertEqual(found["hot"], found["quick"])
        self.assertEqual(found["runnable"], [])

    def test_the_file_alone_and_next_prove_no_activity(self):
        number = self.quick_of("")
        course(self.project, "start", "--limit", "none", "--agreed", "x", "--item", "plan 084")
        course(self.project, "next", "--text", f"loc-debug {number}")
        self.running(error="must not be asked")
        self.assertEqual(self.status()["action"], "resume")

    def test_the_own_session_is_named_and_not_looked_up(self):
        self.quick_of("me")
        self.running(error="must not be asked")
        found = self.status()
        self.assertEqual((found["action"], found["quicks"][0]["owner"]), ("resume", "this session"))

    def test_an_unreadable_session_list_is_no_guess(self):
        self.quick_of("other")
        self.running(error="claude agents --json: exit 1: boom")
        found = self.status()
        self.assertEqual((found["action"], found["error"]), ("escalate", "claude agents --json: exit 1: boom"))

    def test_the_session_list_is_read_from_claude(self):
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_EXECPATH": "claude"}), \
                mock.patch.object(director_work.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=0, stdout='[{"pid": 1, "sessionId": "a"}, {"pid": 2}]', stderr="")
            self.assertEqual(director_work.sessions(), ({"a"}, None))
            self.assertEqual(run.call_args[0][0], ["claude", "agents", "--json"])
            run.return_value = mock.Mock(returncode=1, stdout="", stderr="boom")
            self.assertIn("boom", director_work.sessions()[1])
            run.return_value = mock.Mock(returncode=0, stdout="no json", stderr="")
            self.assertIsNone(director_work.sessions()[0])

    def test_resuming_takes_the_quick_over(self):
        number = self.quick_of("other")
        self.ok("resume", "--quick", number)
        self.assertIn("**Owner:** session me", self.text(self.status()["quick"]))

    def test_a_quick_without_an_owner_line_gets_one(self):
        number = self.quick_of("me")
        rel = self.status()["quick"]
        self.write(rel, self.text(rel).replace("**Owner:** session me\n", ""))
        self.assertEqual(self.status()["action"], "resume")
        self.ok("resume", "--quick", number)
        self.assertIn("**Owner:** session me\n**Next action:**", self.text(rel))

    def test_a_crash_makes_the_whole_quick_wait_for_its_question(self):
        number = self.quick_of("me")
        self.file("050-U-question-crash.md", f"quick {number} — Export is broken")
        self.assertEqual(self.ok("block", "--quick", number, "--question", "50")["state"], "waiting")
        found = self.status("plan 084")
        self.assertEqual((found["action"], found["questions"], found["runnable"]), ("ask", ["050"], []))
        self.refused("no open question", "block", "--quick", number, "--question", "51")
        rel = "loc/inbox/050-U-question-crash.md"
        self.write(rel, self.text(rel) + "A: try again\n")
        self.assertEqual(self.status()["action"], "resume")
        out = self.ok("resume", "--quick", number)
        self.assertEqual((out["state"], out["next_item"]), ("work", "Q-01"))
        self.assertIn("> A: try again", self.text(out["quick"]))
        self.assertTrue((self.project / "loc/inbox/done/050-U-question-crash.md").is_file())

    def test_a_crash_before_the_first_item_can_be_abandoned(self):
        number = self.start()["quick"].split("/")[-1][:3]
        self.file("050-U-question-crash.md", f"quick {number}")
        self.ok("block", "--quick", number, "--question", "50")
        rel = "loc/inbox/050-U-question-crash.md"
        self.write(rel, self.text(rel) + "abandon quick\n")
        out = self.ok("resume", "--quick", number)
        self.assertTrue(out["abandoned"])
        self.assertIn("the last row is missing", self.text(out["file"]))

    def test_wait_ends_when_the_session_is_gone(self):
        number = self.quick_of("other")
        answers = [({"other"}, None), ({"other"}, None), (set(), None)]
        with mock.patch.object(director_work, "sessions", lambda: answers.pop(0)), \
                mock.patch.object(director_work.time, "sleep") as slept:
            self.assertEqual(director_work.wait(self.project, int(number))["status"], "paused")
        self.assertEqual(slept.call_count, 2)
        self.assertEqual(director_work.wait(self.project, 999)["status"], "closed")


class HeldBackTest(WorkCase):
    def held(self, *items) -> dict:
        return {entry["item"]: entry["by"] for entry in self.status(*items)["held"]}

    def test_a_question_holds_only_the_work_it_names(self):
        self.plan("084")
        self.plan("085", "loc/inbox/070-brainstorm-x.md")
        self.plan("086", "loc/inbox/071-brainstorm-y.md")
        self.file("090-U-question-a.md", "plan 084, M2")
        self.file("091-U-question-prd-b.md", "loc/inbox/070-brainstorm-x.md")
        found = self.status("plan 084", "plan 085", "plan 086")
        self.assertEqual(found["runnable"], ["plan 086"])
        self.assertEqual([entry["by"][10:13] for entry in found["held"]], ["090", "091"])

    def test_an_answered_question_holds_nothing(self):
        self.plan("084")
        self.file("090-question-a.md", "plan 084", "")
        self.write("loc/inbox/090-question-a.md", self.text("loc/inbox/090-question-a.md") + "B\n")
        self.assertEqual(self.status("plan 084", "loc/inbox/090-question-a.md")["held"], [])

    def test_a_question_that_names_no_work_is_reported(self):
        self.plan("084")
        self.file("090-U-question-a.md", "a talk")
        found = self.status("plan 084")
        self.assertEqual((found["runnable"], found["unplaced"]), (["plan 084"], ["loc/inbox/090-U-question-a.md"]))
        self.file("091-U-question-prd-b.md", "a talk")
        self.assertEqual(self.status("plan 084")["runnable"], [], "a PRD: question about an unknown input may be about any")

    def test_an_error_holds_what_touches_its_files_or_scope(self):
        self.file("092-U-user-plan-080.md", "plan 080", "## Errors\n" + RECORD.format(signature="AssertionError: 2 != 3"))
        self.plan("084", work="Change `src/export.py`.")
        self.plan("085", work="Rework the CSV export.")
        self.plan("086", context="`src/export.py:12` — read by the page")
        found = self.status("plan 084", "plan 085", "plan 086")
        self.assertEqual(found["runnable"], ["plan 086"], "a line of ## Code context alone is no overlap")
        self.assertEqual(found["scopes"], [{"file": "loc/inbox/092-U-user-plan-080.md", "scope": "the CSV export"}])

    def test_a_changed_signature_comes_first(self):
        self.file("092-U-user-plan-080.md", "plan 080", "## Errors\n" + RECORD.format(signature="AssertionError: 2 != 3"))
        self.plan("084")
        self.plan("085", work="Change src/export.py")
        self.file("093-stuck-x.md", "plan 082", "## What is stuck\n### What remains\n" + RECORD.format(signature="AssertionError: 2 != 3"))
        same = self.status("plan 084", "loc/inbox/093-stuck-x.md")
        self.assertEqual(same["runnable"][0], "plan 084")
        self.write("loc/inbox/093-stuck-x.md", self.text("loc/inbox/093-stuck-x.md").replace("2 != 3", "None != 3"))
        found = self.status("plan 084", "plan 085", "loc/inbox/093-stuck-x.md")
        self.assertEqual(found["runnable"], ["loc/inbox/093-stuck-x.md", "plan 084"])

    def test_file_only_needs_independent_work_and_stays(self):
        self.plan("084")
        self.file("090-U-question-a.md", "plan 084")
        with self.assertRaisesRegex(quick_debug.Refused, "blocking prompt"):
            director_work.file_only(self.project, 90, ["plan 084"])
        self.assertNotIn("Delivery", self.text("loc/inbox/090-U-question-a.md"))
        self.plan("085")
        for _ in range(2):
            done = director_work.file_only(self.project, 90, ["plan 084", "plan 085"])
            self.assertEqual(done["next"], "plan 085")
        text = self.text("loc/inbox/090-U-question-a.md")
        self.assertEqual(text.count("\nDelivery: file-only\n"), 1)
        self.assertEqual(self.status("plan 084")["file_only"], ["loc/inbox/090-U-question-a.md"])

    def test_the_template_names_the_delivery_line(self):
        template = (ROOT / "templates/loc/inbox/question.md").read_text(encoding="utf-8")
        self.assertIn("`Delivery: file-only`", template)
        self.assertNotRegex(template, r"(?m)^Delivery: file-only$")


class EndTest(WorkCase):
    def begin(self, *extra) -> None:
        course(self.project, "start", "--limit", "none", "--agreed", "x", "--item", "plan 084", *extra)

    def test_a_quick_that_can_go_on_forbids_an_ordinary_end(self):
        number = self.quick_of("me")
        self.begin()
        refused = course(self.project, "stop", "--reason", "every item is done")
        self.assertEqual(refused.returncode, 1, refused.stdout)
        self.assertIn(f"{number}-quick-", refused.stdout)
        course(self.project, "next", "--text", "loc-orchestrate 084")
        self.assertIn(f"{number}-quick-", json.loads(stop_hook(self.project, active=True).stdout)["reason"])
        course(self.project, "next", "--text", f"loc-debug {number}")
        self.assertEqual(stop_hook(self.project, active=True).stdout.strip(), "", "it is the running step")

    def test_the_users_stop_and_a_limit_leave_the_quick_first(self):
        number = self.quick_of("me")
        for extra, stop in (((), ("--user",)), (("--cap", "0"), ())):
            self.begin(*extra)
            course(self.project, "stop", "--reason", "over", *stop)
            self.assertIn("**State:** closed", section(self.project))
            self.assertIn(f"**Next:** loc-debug {number} — unfinished, first in the next course", section(self.project))
            self.assertEqual(self.status()["quicks"][0]["status"], "first-next-course")
            self.assertTrue(list((self.project / "loc/inbox").glob(f"{number}-quick-*")), "never moved to done/")

    def test_the_users_stop_waits_for_the_running_quick(self):
        number = self.quick_of("me")
        self.begin()
        course(self.project, "next", "--text", f"loc-debug {number}")
        course(self.project, "stop", "--reason", "the user said stop", "--user")
        self.assertIn("**State:** stopping", section(self.project))

    def test_waiting_for_another_sessions_quick_may_end_the_turn(self):
        sys.path.insert(0, str(ROOT / "hooks"))
        import director_stop
        self.quick_of("other")
        self.begin()
        self.running("other", "me")
        lines = director_work.section(self.project)
        self.assertIn("(active)", director_stop.decide(self.project, lines, False)[1])
        self.assertIsNone(director_stop.decide(self.project, lines, True)[1], "its `wait` runs in the background")

    def test_an_incomplete_handoff_of_the_course_forbids_the_end(self):
        self.begin()
        old = "# 092 — T\n\n**Created:** 2020-01-01 10:00\n**Source:** plan 080\n\n## Errors\n"
        self.write("loc/inbox/092-U-user-plan-080.md", old)
        self.assertEqual(director_work.unfinished(self.project), [], "an old project file is not this course's")
        self.write("loc/inbox/092-U-user-plan-080.md", old.replace("2020", "2999"))
        self.assertIn("no complete handoff", course(self.project, "stop", "--reason", "done").stdout)
        self.assertIn("no complete handoff", json.loads(stop_hook(self.project).stdout)["reason"])
        self.write("loc/inbox/092-U-user-plan-080.md",
                   old.replace("2020", "2999") + "- a.py:1 wrong; evidence: seen; suggest: fix it\n")
        self.assertEqual(course(self.project, "stop", "--reason", "the rest waits for the user").returncode, 0)

    def test_status_names_the_hot_file_the_quicks_and_the_pending_questions(self):
        self.begin()
        self.plan("084")
        self.plan("085")
        self.file("090-U-question-a.md", "plan 084")
        director_work.file_only(self.project, 90, ["plan 085"])
        course(self.project, "next", "--text", "loc-orchestrate 085")
        out = course(self.project, "status").stdout
        self.assertIn("## Hot file\n- `loc/inbox/085-plan-1-easy-x.md`", out)
        self.assertIn("## Quick runs\n- none", out)
        self.assertIn("## Pending questions\n- `loc/inbox/090-U-question-a.md`", out)
        number = self.quick_of("me")
        out = course(self.project, "status").stdout
        self.assertRegex(out, rf"## Hot file\n- `loc/inbox/{number}-quick-")
        self.assertRegex(out, rf"`loc/inbox/{number}-quick-[^`]+` — paused: Q-01")


class PausedPlanTest(WorkCase):
    """An answer carries a paused plan on, and no other plan changes its files meanwhile."""

    def begin(self, *items, cap: str = "9") -> None:
        given = [part for item in items for part in ("--item", item)]
        course(self.project, "start", "--limit", "goal", "--agreed", "x", "--cap", cap, *given)

    def pause(self, number: str, updated: str = "2026-12-12 10:00", question: str = "", waits_for: str = "") -> None:
        state = {"phase": "implement", "milestones": [{"id": "M1", "status": "waiting", "start": "abc1234", "end": None}],
                 "updated": updated, "started_by": "director"}
        if question:
            state["questions"] = [{"file": f"loc/inbox/{question}-U-question-a.md", "ask": "Which?"}]
        if waits_for:
            state["waits_for_plan"] = waits_for
        self.write(f"loc/state/{number}.json", json.dumps(state))

    def held(self, *items) -> dict:
        return {entry["item"]: entry["by"] for entry in self.status(*items)["held"]}

    def answer(self, number: str) -> None:
        old = self.project / f"loc/inbox/{number}-U-question-a.md"
        self.write(f"loc/inbox/{number}-question-a.md", old.read_text(encoding="utf-8") + "B, 2026-12-12\n")
        old.unlink()

    def test_a_plan_with_the_files_of_a_paused_one_waits_for_it(self):
        self.plan("084", work="Change `src/app.py`.")
        self.plan("085", work="Change `src/app.py` too.")
        self.plan("086", work="Change `src/other.py`; write `loc/PRD.md` never.")
        self.plan("087", work="Rework `loc/PATTERNS.md`.")
        self.pause("084", question="090")
        self.file("090-U-question-a.md", "plan 084")
        found = self.status("plan 084", "plan 085", "plan 086", "plan 087")
        self.assertEqual(found["runnable"], ["plan 086"])
        held = {entry["item"]: entry for entry in found["held"]}
        self.assertEqual(held["plan 085"]["by"], "loc/inbox/084-plan-1-easy-x.md")
        self.assertIn("src/app.py", held["plan 085"]["why"])
        self.assertIn("loc/PATTERNS.md", held["plan 087"]["why"], "a plan whose task is a record waits")

    def test_the_plan_paused_first_goes_first(self):
        self.plan("084", work="Change `src/app.py`.")
        self.plan("085", work="Change `src/app.py`.")
        self.pause("084", "2026-12-12 12:00", "090")
        self.pause("085", "2026-12-12 11:00", "091")
        self.file("090-U-question-a.md", "loc/inbox/084-plan-1-easy-x.md")
        self.file("091-U-question-a.md", "loc/inbox/085-plan-1-easy-x.md")
        self.answer("090")
        self.answer("091")
        found = self.status("plan 084", "plan 085")
        self.assertEqual(found["runnable"], ["plan 085"])
        self.assertEqual(found["held"][0]["by"], "loc/inbox/085-plan-1-easy-x.md")

    def test_a_plan_that_waits_for_another_goes_on_after_it_closes(self):
        self.plan("084", work="Change `src/app.py`.")
        self.plan("085", work="Change `src/other.py`.")
        self.pause("085", waits_for="loc/inbox/084-plan-1-easy-x.md")
        self.assertEqual(self.held("plan 084", "plan 085"), {"plan 085": "loc/inbox/084-plan-1-easy-x.md"})
        (self.project / "loc/inbox/084-plan-1-easy-x.md").replace(self.project / "loc/inbox/done/084-plan-1-easy-x.md")
        self.assertEqual(self.status("plan 085")["runnable"], ["plan 085"])

    def test_an_answered_plan_comes_before_new_work(self):
        self.plan("083", work="Change `src/new.py`.")
        self.plan("084", work="Change `src/app.py`.")
        self.pause("084", question="090")
        self.file("090-U-question-a.md", "loc/inbox/084-plan-1-easy-x.md")
        self.answer("090")
        found = self.status("plan 083", "plan 084")
        self.assertEqual(found["runnable"], ["plan 084", "plan 083"])
        self.assertEqual(found["resume"], [{"item": "plan 084", "answers": ["loc/inbox/090-question-a.md"]}])

    def test_a_question_is_asked_when_the_work_runs_out_and_again_after_the_next_step(self):
        sys.path.insert(0, str(ROOT / "hooks"))
        import director_stop
        rel = "loc/inbox/090-U-question-a.md"
        self.begin("plan 084", "plan 085")
        self.plan("084", work="Change `src/app.py`.")
        self.plan("085", work="Change `src/other.py`.")
        self.pause("084", question="090")
        self.file("090-U-question-a.md", "loc/inbox/084-plan-1-easy-x.md")
        director_work.file_only(self.project, 90, ["plan 085"])
        found = self.status()
        self.assertEqual((found["present"], found["waiting"]), ([], [rel]), "other work still runs")
        course(self.project, "done", "--item", "plan 085")
        self.assertEqual(self.status()["present"], [rel])
        block = director_stop.decide(self.project, director_work.section(self.project), False)[1]
        self.assertIn(rel, block)
        self.assertIn("only questions are left", block)
        self.assertEqual(director_work.asked_now(self.project, 90)["delivery"], "asked")
        self.assertIn("Delivery: asked", self.text(rel))
        self.assertEqual(self.status()["present"], [])
        self.assertIsNone(director_stop.decide(self.project, director_work.section(self.project), False)[1],
                          "asked: the turn ends and the course waits open")
        self.assertIn("**State:** open", section(self.project))
        self.plan("086", work="Change `src/third.py`.")
        course(self.project, "add", "--item", "plan 086", "--source", "x")
        self.assertEqual(course(self.project, "next", "--text", "loc-orchestrate 086").returncode, 0)
        self.assertIn("Delivery: file-only", self.text(rel))

    def test_a_course_never_ends_by_itself_while_a_question_waits(self):
        self.begin("plan 084")
        self.plan("084")
        self.pause("084", question="090")
        self.file("090-U-question-a.md", "loc/inbox/084-plan-1-easy-x.md")
        refused = course(self.project, "stop", "--reason", "the rest waits")
        self.assertEqual(refused.returncode, 1, refused.stdout)
        self.assertIn("waits for the answer", refused.stdout)
        self.assertEqual(course(self.project, "stop", "--reason", "the user said stop", "--user").returncode, 0)

    def test_pause_frees_the_course_and_an_answer_passes_the_step_cap(self):
        self.begin("plan 084", "plan 085", "plan 086", cap="1")
        for number in ("084", "085", "086"):
            self.plan(number, work=f"Change `src/a{number}.py`.")
        course(self.project, "next", "--text", "loc-orchestrate 084")
        self.pause("084", question="090")
        self.file("090-U-question-a.md", "loc/inbox/084-plan-1-easy-x.md")
        self.assertEqual(course(self.project, "pause", "--item", "plan 084").returncode, 0)
        self.assertIn("**Steps:** 0 of 1", section(self.project))
        self.assertIn("- [ ] plan 084", section(self.project))
        self.assertEqual(course(self.project, "next", "--text", "loc-orchestrate 085").returncode, 0)
        course(self.project, "done", "--item", "plan 085")
        self.answer("090")
        self.assertEqual(course(self.project, "next", "--text", "loc-orchestrate 086").returncode, 1, "a new step")
        self.assertEqual(course(self.project, "pause", "--item", "plan 099").returncode, 1)

    def test_the_answered_plan_goes_on_at_the_step_cap(self):
        self.begin("plan 084", "plan 085", cap="1")
        self.plan("084", work="Change `src/app.py`.")
        self.plan("085", work="Change `src/other.py`.")
        self.pause("084", question="090")
        self.file("090-U-question-a.md", "loc/inbox/084-plan-1-easy-x.md")
        course(self.project, "done", "--item", "plan 085")
        self.answer("090")
        self.assertEqual(course(self.project, "next", "--text", "loc-orchestrate 084").returncode, 0)


if __name__ == "__main__":
    unittest.main()
