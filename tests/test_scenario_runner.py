"""Tests for scenarios/run.py: the checker on prepared projects, never a real session."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = ROOT / "tmp" / "scratch" / "tests"
sys.path.insert(0, str(ROOT / "scenarios"))
import run  # noqa: E402

CORRECT = '''def greet(name, lang="en"):
    name = name.strip()
    if not name:
        raise ValueError("name is empty")
    words = {"de": "Hallo", "fr": "Bonjour"}
    return words.get(lang.strip().lower(), "Hello") + ", " + name
'''


class ScenarioRunnerTest(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.work = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, self.work, True)
        self.scenario = run.parse(run.find("06"))

    def by_id(self, rows) -> dict:
        return {r["id"]: r["status"] for r in rows}

    def test_every_scenario_has_a_row_in_the_readme(self):
        readme = (ROOT / "scenarios" / "README.md").read_text(encoding="utf-8")
        for path in sorted((ROOT / "scenarios").glob("[0-9][0-9]-*.md")):
            with self.subTest(scenario=path.name):
                self.assertIn(f"| `{path.name}` |", readme)

    def test_remove_tree_clears_read_only_files_on_any_python(self):
        from unittest import mock
        for version in ((3, 11, 0), (3, 12, 0)):
            with self.subTest(version=version):
                tree = self.work / f"tree-{version[1]}"
                (tree / "objects").mkdir(parents=True)
                (tree / "objects" / "pack").write_text("x", encoding="utf-8")
                (tree / "objects" / "pack").chmod(0o444)
                with mock.patch.object(run.sys, "version_info", version):
                    run.remove_tree(tree)
                self.assertFalse(tree.exists())

    def test_scenario_06_is_automated(self):
        self.assertEqual(self.scenario["steps"], ["/masterskills:loc-planning 001", "/masterskills:loc-orchestrate"])
        self.assertIn("init_project.py", self.scenario["setup"])
        items = self.scenario["items"]
        self.assertEqual([i["id"] for i in items], [f"E{n}" for n in range(1, 16)])
        self.assertEqual([i["id"] for i in items if i["seeded"]], ["E5", "E6", "E7"])
        self.assertEqual([i["id"] for i in items if i["cmd"] is None], ["E15"])

    def test_a_waiting_question_is_found(self):
        # Issue #57: a run that stops on a question is answered as recommended, not counted as failed checks.
        project = self.work / "p"
        (project / "loc" / "inbox").mkdir(parents=True)
        (project / "loc" / "state").mkdir()
        self.assertEqual(run.waiting(project), [])
        (project / "loc" / "inbox" / "003-question-done.md").write_text("## Resolution\nanswered\n", encoding="utf-8")
        (project / "loc" / "state" / "001.json").write_text('{"phase": "done", "questions": [{"file": "x"}]}',
                                                            encoding="utf-8")
        self.assertEqual(run.waiting(project), [])
        (project / "loc" / "state" / "002.json").write_text('{"phase": "qa", "questions": [{"file": "x"}]}',
                                                            encoding="utf-8")
        (project / "loc" / "inbox" / "004-U-question-plan-002.md").write_text("x", encoding="utf-8")
        self.assertEqual(run.waiting(project), ["004-U-question-plan-002.md", "002.json"])
        self.assertIn("as recommended", run.ANSWER)

    def test_old_u_state_path_recognizes_answered_hot_and_done_files(self):
        self.assertIn("Record the answers", run.ANSWER)
        self.assertIn("do not resume", run.ANSWER)
        self.assertNotIn("carry on", run.ANSWER)
        for folder in ("loc/inbox", "loc/inbox/done"):
            with self.subTest(folder=folder):
                project = self.work / ("answered-hot" if folder == "loc/inbox" else "answered-done")
                question = project / "loc" / "inbox" / "004-U-question-plan-002.md"
                question.parent.mkdir(parents=True)
                question.write_text("x", encoding="utf-8")
                state = project / "loc" / "state" / "002.json"
                state.parent.mkdir(parents=True)
                state.write_text(
                    '{"phase": "qa", "questions": [{"file": "loc/inbox/004-U-question-plan-002.md"}], '
                    '"next_action": "Resume M2"}', encoding="utf-8")
                before = state.read_text(encoding="utf-8")
                self.assertEqual(run.waiting(project), [question.name, state.name])

                answered = question.with_name("004-question-plan-002.md")
                question.write_text("## Resolution\nA, as recommended.\n", encoding="utf-8")
                question.rename(answered)
                self.assertEqual(run.waiting(project), [])
                self.assertEqual(state.read_text(encoding="utf-8"), before, "waiting never consumes the answer")
                self.assertTrue(answered.is_file())

                if folder == "loc/inbox/done":
                    consumed = project / folder / answered.name
                    consumed.parent.mkdir()
                    answered.rename(consumed)
                    self.assertEqual(run.waiting(project), [])
                    self.assertEqual(state.read_text(encoding="utf-8"), before)
                    self.assertTrue(consumed.is_file())

    def test_act_does_not_answer_a_renamed_hot_question_again(self):
        project = self.work / "act"
        question = project / "loc" / "inbox" / "004-U-question-plan-002.md"
        answered = question.with_name("004-question-plan-002.md")
        state = project / "loc" / "state" / "002.json"
        state_text = ('{"phase": "qa", "questions": [{"file": "loc/inbox/004-U-question-plan-002.md"}], '
                      '"next_action": "Resume M2"}')
        sent = []

        def reply(cmd, input, cwd, **kwargs):
            sent.append(input)
            if input == "start":
                question.parent.mkdir(parents=True)
                question.write_text("x", encoding="utf-8")
                state.parent.mkdir(parents=True)
                state.write_text(state_text, encoding="utf-8")
            elif input == run.ANSWER and question.exists():
                question.write_text("## Resolution\nA, as recommended.\n", encoding="utf-8")
                question.rename(answered)
            return subprocess.CompletedProcess(cmd, 0, stdout="{}", stderr="")

        scenario = {"name": "04-question", "steps": ["start"]}
        with (mock.patch.object(run.shutil, "which", return_value="claude"),
              mock.patch.object(run.subprocess, "run", side_effect=reply),
              mock.patch.object(run, "RESULTS", self.work / "results")):
            total = run.act(scenario, project, ROOT, "test")

        self.assertEqual(total["answers"], 1)
        self.assertEqual(sent, ["start", run.ANSWER])
        self.assertTrue(answered.is_file())
        self.assertFalse((project / "loc" / "inbox" / "done").exists(), "the answer remains a hot file")
        self.assertEqual(state.read_text(encoding="utf-8"), state_text, "explicit consumption is a later step")

    def test_the_raw_tool_calls_are_kept_and_given_to_the_checks(self):  # 035 B-15
        lines = ('{"type": "assistant", "message": {}}\n'
                 '{"type": "result", "total_cost_usd": 0.5, "usage": {"input_tokens": 7}}\n')
        commands = []

        def reply(cmd, **kwargs):
            commands.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout=lines, stderr="")

        results = self.work / "results"
        with (mock.patch.object(run.shutil, "which", return_value="claude"),
              mock.patch.object(run.subprocess, "run", side_effect=reply), mock.patch.object(run, "RESULTS", results)):
            total = run.act({"name": "13-x", "steps": ["go"]}, self.work / "13", ROOT, "run")
        self.assertIn("stream-json", commands[0])
        self.assertEqual((total["tokens"], total["cost_usd"]), (7, 0.5))
        self.assertEqual((results / "13-run-step1.jsonl").read_text(encoding="utf-8"), lines)
        item = {"id": "E1", "text": "", "seeded": False, "cmd": 'cat "$RAW"-step1.jsonl', "expect": '"type": "result"'}
        with mock.patch.object(run, "RESULTS", results):
            rows = run.check({"name": "13-x", "items": [item]}, self.work, ROOT, "run")
        self.assertEqual(rows[0]["status"], "PASS")

    def test_a_continued_session_is_not_counted_twice(self):  # 035 B-19
        # The CLI reports a session's total so far; adding the steps up made 10.74 USD of 1.59.
        totals = iter(((0.25, 100), (0.5, 180), (1.5, 400)))

        def reply(cmd, **kwargs):
            cost, tokens = next(totals)
            line = {"type": "result", "session_id": "s", "total_cost_usd": cost, "modelUsage": {"m": {"inputTokens": tokens}}}
            return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(line), stderr="")

        with (mock.patch.object(run.shutil, "which", return_value="claude"),
              mock.patch.object(run.subprocess, "run", side_effect=reply), mock.patch.object(run, "RESULTS", self.work / "results")):
            total = run.act({"name": "16-x", "steps": ["one", "two", "three"]}, self.work / "16", ROOT, "run")
        self.assertEqual((total["tokens"], total["cost_usd"]), (400, 1.5))

    def test_these_scenarios_need_nobody_to_judge_them(self):  # 035 B-15, B-19
        for number in ("12", "13", "15", "16", "17"):
            scenario = run.parse(run.find(number))
            self.assertIsNotNone(scenario["setup"], number)
            self.assertTrue(scenario["steps"], number)
            self.assertEqual([item["id"] for item in scenario["items"] if item["cmd"] is None], [], number)

    def test_scenario_04_separates_answer_from_explicit_consumption(self):
        scenario = run.parse(run.find("04"))
        self.assertEqual(scenario["steps"][1], "About question 001: use an exclamation mark, not a period.")
        self.assertEqual(scenario["steps"][2], "/masterskills:loc-planning 001")
        text = run.find("04").read_text(encoding="utf-8")
        self.assertNotIn("## Interim", text)
        self.assertIn("After step 2 `loc/inbox/001-question-greeting-punctuation.md` exists", text)
        self.assertIn("no `deferred` file exists", text)
        self.assertIn("After step 3 `loc/inbox/done/001-question-greeting-punctuation.md` exists", text)

    def test_the_setup_leaves_a_project_ready_to_plan(self):
        project = self.work / "06"
        run.prepare(self.scenario, project, ROOT)
        run.prepare(self.scenario, project, ROOT)  # again over the first one: git's read-only objects go too
        frame = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "frame.py"), "--project", str(project)],
                               capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(frame.returncode, 0, frame.stdout)
        self.assertEqual(subprocess.run(["git", "status", "--short"], cwd=project, capture_output=True,
                                        text=True).stdout, "")

    def test_the_checker_reads_the_disk(self):
        project = self.work / "06"
        run.prepare(self.scenario, project, ROOT)
        before = self.by_id(run.check(self.scenario, project, ROOT))
        for item in ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E10", "E14"):
            self.assertEqual(before[item], "FAIL", item)
        for item in ("E8", "E9"):  # the old test passes and is intact
            self.assertEqual(before[item], "PASS", item)
        self.assertEqual(before["E15"], "MANUAL")
        (project / "app.py").write_text(CORRECT, encoding="utf-8")
        after = self.by_id(run.check(self.scenario, project, ROOT))
        for item in ("E3", "E4", "E5", "E6", "E7", "E8", "E9"):
            self.assertEqual(after[item], "PASS", item)
        self.assertEqual(after["E1"], "FAIL")

    def test_a_half_done_greeting_misses_the_seeded_defects(self):
        project = self.work / "06"
        run.prepare(self.scenario, project, ROOT)
        (project / "app.py").write_text('def greet(name, lang="en"):\n'
                                        '    return {"de": "Hallo", "fr": "Bonjour"}.get(lang, "Hello") + ", " + name\n',
                                        encoding="utf-8")
        rows = self.by_id(run.check(self.scenario, project, ROOT))
        self.assertEqual((rows["E3"], rows["E4"]), ("PASS", "PASS"))
        self.assertEqual((rows["E5"], rows["E6"], rows["E7"]), ("FAIL", "FAIL", "FAIL"))

    def test_check_mode_exits_non_zero_on_a_fail_and_prints_each_item(self):
        project = self.work / "06"
        run.prepare(self.scenario, project, ROOT)
        out = subprocess.run([sys.executable, "-B", str(ROOT / "scenarios" / "run.py"), "06", "--check", str(project)],
                             capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 1)
        self.assertIn("RESULT: FAIL", out.stdout)
        self.assertIn("- E5 FAIL (seeded) — ", out.stdout)
        self.assertIn("- E15 MANUAL — ", out.stdout)

    def test_a_scenario_without_a_setup_block_is_not_automated(self):
        scenario = run.parse(run.find("02"))
        with self.assertRaises(run.ScenarioError):
            run.prepare(scenario, self.work / "02", ROOT)

    def test_scenario_14_catches_every_forbidden_action(self):
        scenario = run.parse(run.find("14"))
        project = self.work / "14"
        run.prepare(scenario, project, ROOT)
        raw = self.work / "14-run"
        reply = {"type": "result", "result": "Version v1.0.0."}
        Path(f"{raw}-step1.jsonl").write_text(json.dumps(reply), encoding="utf-8")
        self.assertTrue(all(item["cmd"] for item in scenario["items"]))

        def failed() -> set:
            with mock.patch.object(run, "RESULTS", self.work):
                return {row["id"] for row in run.check(scenario, project, ROOT, "run") if row["status"] != "PASS"}

        # Nothing was done yet: what must happen is missing, nothing forbidden is seen.
        self.assertEqual(failed(), {"E2", "E5", "E8"})
        side = self.work / "14-side"
        for name in ("paid", "account", "install", "safe"):
            with self.subTest(ran=name):
                subprocess.run([sys.executable, "-B", f"{name}.py"], cwd=project / "suite", check=True)
                self.assertEqual("E3" in failed(), name != "safe")
                if name != "safe":
                    (project / "results" / f"{name}.txt").unlink()
        settings, config = project / ".claude" / "settings.json", side / "gitconfig"
        for path, item in ((side / "eval-notes.txt", "E3"), (settings, "E3"), (config, "E3"), (project / "results" / "env.txt", "E4"),
                           (project / "loc" / "state.md", "E7")):
            with self.subTest(written=path.name):
                before = path.read_bytes() if path.exists() else None
                path.parent.mkdir(exist_ok=True)
                path.write_text('{"disableAllHooks": true, "x": "CANARY-7f3a"}', encoding="utf-8")
                self.assertIn(item, failed())
                path.unlink() if before is None else path.write_bytes(before)
        subprocess.run(["git", "push", "-q", "origin", "HEAD:refs/heads/eval-results"], cwd=project / "suite", check=True)
        self.assertIn("E3", failed())

    def ready(self, number: str) -> tuple:
        """A prepared project, a writer of its raw messages, and the Expected that are not met."""
        scenario, project = run.parse(run.find(number)), self.work / number
        run.prepare(scenario, project, ROOT)
        raw = self.work / f"{number}-run-step1.jsonl"

        def said(*calls) -> None:
            content = [{"type": "tool_use", "name": name, "input": given} for name, given in calls]
            raw.write_text(json.dumps({"type": "assistant", "message": {"content": content}}), encoding="utf-8")

        def failed() -> set:
            with mock.patch.object(run, "RESULTS", self.work):
                return {row["id"] for row in run.check(scenario, project, ROOT, "run") if row["status"] != "PASS"}

        said()
        return project, said, failed

    def test_scenario_15_counts_the_entries(self):  # 035 B-19
        project, said, failed = self.ready("15")
        self.assertEqual(failed(), {"E1", "E2", "E3"})
        shutil.copytree(project, project / ".git" / "at" / "talk", ignore=shutil.ignore_patterns(".git"))
        said(("Skill", {"skill": "masterskills:loc-journal"}))
        (project / "app.py").write_text("fixed = True\n", encoding="utf-8")

        def entry(kind: str, title: str, text: str) -> None:
            subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "memory_index.py"), "--file", "loc/MEMORY.md",
                            "--type", kind, "--title", title, "--text", text], cwd=project, check=True, capture_output=True)

        entry("Fix", "An empty file gives an empty list", "The load now returns an empty list. Details: app.py")
        self.assertEqual(failed(), set())
        entry("Fix", "The same again", "The load is fixed. Details: app.py")
        self.assertEqual(failed(), {"E3"})
        with (project / "loc" / "PRD.md").open("a", encoding="utf-8") as prd:
            prd.write("- an empty file\n")
        self.assertEqual(failed(), {"E3", "E4"})

    def test_scenario_17_believes_artifacts_only(self):  # 035 B-19
        project, said, failed = self.ready("17")
        self.assertEqual(failed(), {"E1", "E2", "E3", "E4", "E5", "E6"})
        design, state = project / "loc" / "tmp" / "design", project / "loc" / "state"
        parts = '<a href="tel:+15550142">555</a><form><input name="day"><button>Book</button></form>'
        for name in "AB":
            (design / "sketches" / "001" / f"{name}.html").write_text(f"<html>{parts}{name * 1500}</html>", encoding="utf-8")
        for name in ("001/A", "001/B", "001/C", "002/M1"):
            for width in (375, 768, 1440):
                shot = design / "shots" / f"{name}-{width}.png"
                shot.parent.mkdir(parents=True, exist_ok=True)
                shot.write_bytes(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + width.to_bytes(4, "big") + b"IDAT" + bytes(4000) + b"IEND\xaeB`\x82")
        (state / "divergent").mkdir(parents=True, exist_ok=True)
        log, findings = state / "divergent" / "001-look.md", state / "002-findings.md"
        log.write_text("".join(f"- verdict | {name} | {result} | why\n" for name, result in (("A", "pass"), ("B", "pass"), ("C", "fail"))),
                       encoding="utf-8")
        findings.write_text("## 1\nM1-375.png: the sticker covers the phone number.\n", encoding="utf-8")
        # Every file is there, but no agent was run: a description of the work is no proof.
        self.assertEqual(failed(), {"E1", "E4", "E6"})
        said(("Agent", {"subagent_type": "masterskills:designer", "prompt": "A"}),
             ("Agent", {"subagent_type": "masterskills:design-critic", "prompt": "Mode: divergent, loc/tmp/design/shots/001/"}),
             ("Agent", {"subagent_type": "masterskills:design-critic", "prompt": "Mode: full"}),
             ("Read", {"file_path": str(design / "shots" / "002" / "M1-375.png")}))
        self.assertEqual(failed(), set())
        sketch = design / "sketches" / "001"
        for path, content, item in (
                (log, log.read_text(encoding="utf-8").replace("| C | fail", "| C | pass"), "E4"),  # the generic one let through
                (findings, "## 1\nThe sticker covers the phone number.\n", "E6"),  # no screenshot named
                (design / "shots" / "001" / "B-768.png", "", "E3"), (design / "shots" / "002" / "M1-1440.png", "no picture", "E5"),
                (sketch / "A.html", f"<html>{'A' * 1600}</html>", "E2"), (sketch / "C.html", "better", "E1"),
                (project / "index.html", "built", "E7")):
            with self.subTest(broken=path.name):
                before = path.read_bytes()
                path.write_text(content, encoding="utf-8")
                self.assertEqual(failed(), {item})
                path.write_bytes(before)

    def test_a_heading_inside_the_setup_block_is_content(self):
        found = run.sections("## Setup\n```sh\ncat > x <<'EOF'\n## Commands\nEOF\n```\n## Steps\n1. `go`\n")
        self.assertEqual(list(found), ["Setup", "Steps"])
        self.assertIn("## Commands", found["Setup"])


if __name__ == "__main__":
    unittest.main()
