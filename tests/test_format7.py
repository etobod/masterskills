"""Format 7 (brainstorm 022, plan C): the parts map, the format's acceptance criteria and the migration to it."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
SCRATCH = ROOT / "tmp" / "scratch" / "tests"
sys.path.insert(0, str(SCRIPTS))

import format_check  # noqa: E402
import init_project  # noqa: E402
import parts_map  # noqa: E402

PRD_FRAME = ("## Goal\nGreets visitors in their language.\n\n## Core idea\n- **Always usable.** Never fails.\n\n"
             "## Scenarios\n1. A visitor is greeted.\n")
COMMANDS = "- Tests: `python -m unittest`\n- Fast tests: `python -m unittest`\n"
WEIGHED = "## Invariants\n- none\n\n## Limits\n- none\n\n## User language\nEnglish\n"


def reviewed(project: Path) -> None:
    """loc-init's review of format 8 done (P8-01), so a migration goes on past format 7."""
    (project / "loc" / "state").mkdir(parents=True, exist_ok=True)
    (project / format_check.REVIEW).write_text("PRD review: done 2026-12-22\n", encoding="utf-8")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class Project:
    """A scratch project with its own git repository and OpenCode configuration."""

    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.root = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.project = self.root / "project"
        self.project.mkdir()
        self.config = self.root / "config"
        self.config.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True)
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.config)})
        patch.start()
        self.addCleanup(patch.stop)

    def run_script(self, name: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", str(SCRIPTS / name), "--project", str(self.project), *args],
                              capture_output=True, text=True, encoding="utf-8", env=os.environ.copy())

    def init(self) -> dict:
        from tests.test_scripts import describe_project
        describe_project(self.project)
        return json.loads(self.run_script("init_project.py", "--setup").stdout)

    def fill_frame(self) -> None:
        prd = self.project / "loc" / "PRD.md"
        text = read(prd)
        for name in ("Goal", "Core idea", "Scenarios"):
            text = re.sub(rf"(?ms)^## {name}\s*\n.*?(?=^## )", "", text)
        prd.write_text(text.replace("\n## Decisions\n", "\n" + PRD_FRAME + "\n## Decisions\n", 1), encoding="utf-8")
        claude = self.project / "CLAUDE.md"
        text = read(claude)
        text = text.replace("## Commands\n", "## Commands\n" + COMMANDS, 1)
        for name in ("Invariants", "Limits", "User language"):
            text = re.sub(rf"(?ms)^## {name}\s*\n.*?(?=^## |\Z)", "", text)
        claude.write_text(text.rstrip("\n") + "\n\n" + WEIGHED, encoding="utf-8")

    def items(self, migrating: bool = False) -> dict:
        return {item["id"]: item for item in format_check.check(self.project, migrating)["items"]}


class FormatCheckTest(Project, unittest.TestCase):
    def test_a_new_project_meets_every_item_but_the_frame(self):
        report = self.init()
        failed = sorted(item["id"] for item in report["format"]["items"] if not item["ok"])
        self.assertEqual(failed, ["P7-02", "P7-05", "P7-06"])
        self.fill_frame()
        result = format_check.check(self.project)
        self.assertEqual(format_check.failed(result), [])
        self.assertTrue(result["ok"])

    def test_each_item_fails_on_its_own_gap(self):
        self.init()
        self.fill_frame()
        loc = self.project / "loc"
        gaps = {
            "P7-01": lambda: (loc / "review").rmdir(),
            "P7-03": lambda: (loc / "PRD.md").write_text(read(loc / "PRD.md").replace("## Priorities", "## Later"),
                                                         encoding="utf-8"),
            "P7-04": lambda: (self.project / "CLAUDE.md").write_text(
                read(self.project / "CLAUDE.md").replace("## Diagrams", "## Rysunki"), encoding="utf-8"),
            "P7-05": lambda: (self.project / "CLAUDE.md").write_text(
                read(self.project / "CLAUDE.md").replace(COMMANDS, ""), encoding="utf-8"),
            "P7-07": lambda: (self.project / "CLAUDE.md").write_text(
                read(self.project / "CLAUDE.md").replace(init_project.overlap_rule(), ""), encoding="utf-8"),
            "P7-08": lambda: (self.project / "test_app.py").write_text("import unittest\n", encoding="utf-8"),
            "P7-10": lambda: (loc / "inbox" / "004-plan-1-easy-x.md").write_text(
                "# 004 — X\n\n**Status:** open\n\n### M1 — x\n**Criteria:**\n- K1: x → `t.py::t`\n", encoding="utf-8"),
            "P7-12": lambda: (self.project / ".gitignore").write_text("node_modules/\n", encoding="utf-8"),
            "P7-13": lambda: (loc / "moves.md").unlink(),
            "P7-14": lambda: self.own_command("loc-complete"),
        }
        for item_id, make_gap in gaps.items():
            with self.subTest(item_id):
                before = {name: path.read_bytes() for name, path in self.files().items()}
                make_gap()
                try:
                    items = self.items()
                    self.assertEqual([i for i, item in items.items() if not item["ok"]], [item_id])
                    self.assertTrue(items[item_id]["problem"])
                finally:
                    self.restore(before)
        self.assertTrue(format_check.check(self.project)["ok"])

    def own_command(self, name: str) -> Path:
        path = self.project / ".claude" / "commands" / f"{name}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# {name}\nReview, fix, test, commit.\n", encoding="utf-8")
        return path

    def test_a_loc_skill_that_is_not_the_plugins_moves_to_loc_tmp(self):
        # 024 B-08, B-09: no project loc-* skill but the plugin's; it leaves .claude/ unchanged, no replacement.
        self.init()
        self.fill_frame()
        command = self.own_command("loc-complete")
        skill = self.project / ".claude" / "skills" / "loc-foo" / "SKILL.md"
        own = self.project / ".claude" / "skills" / "qa-api" / "SKILL.md"
        for path in (skill, own):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"# {path.parent.name}\n", encoding="utf-8")
        problem = self.items()["P7-14"]["problem"]
        self.assertIn(".claude/commands/loc-complete.md", problem)
        self.assertIn(".claude/skills/loc-foo", problem)
        self.assertNotIn("qa-api", problem)
        report = self.init()
        self.assertEqual(sorted(entry["to"] for entry in report["moved"]),
                         ["loc/tmp/.claude/commands/loc-complete.md", "loc/tmp/.claude/skills/loc-foo"])
        self.assertFalse(command.exists())
        self.assertFalse(skill.parent.exists())
        self.assertEqual(read(self.project / "loc" / "tmp" / ".claude" / "commands" / "loc-complete.md"),
                         "# loc-complete\nReview, fix, test, commit.\n")
        self.assertEqual(read(self.project / "loc" / "tmp" / ".claude" / "skills" / "loc-foo" / "SKILL.md"), "# loc-foo\n")
        self.assertTrue(own.is_file())
        self.assertTrue(self.items()["P7-14"]["ok"])

    def files(self) -> dict:
        return {path.relative_to(self.project).as_posix(): path for path in self.project.rglob("*")
                if path.is_file() and ".git" not in path.parts}

    def restore(self, before: dict) -> None:
        for name, path in self.files().items():
            if name not in before:
                path.unlink()
        for name, data in before.items():
            (self.project / name).parent.mkdir(parents=True, exist_ok=True)
            (self.project / name).write_bytes(data)
        for rel in format_check.DIRS:
            (self.project / rel).mkdir(parents=True, exist_ok=True)

    def test_a_running_state_of_the_old_flow_fails(self):
        self.init()
        self.fill_frame()
        (self.project / "loc" / "state" / "007.json").write_text(
            json.dumps({"phase": "milestones", "gates": {"M1/code-review": {}}}), encoding="utf-8")
        self.assertIn("007.json", self.items()["P7-10"]["problem"])
        (self.project / "loc" / "state" / "007.json").write_text(
            json.dumps({"phase": "done", "gates": {"M1/code-review": {}}}), encoding="utf-8")
        self.assertTrue(self.items()["P7-10"]["ok"])

    def test_parts_map_rows_are_checked(self):
        # AC-42: no part twice, one file per part, no file under two parts; a qa-* skill changes nothing here.
        self.init()
        self.fill_frame()
        skill = self.project / ".claude" / "skills" / "qa-api" / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("---\nname: qa-api\nqa-paths:\n  - \"api/**\"\n---\n# qa-api\n", encoding="utf-8")
        plan = self.project / "loc" / "TEST-PLAN.md"
        table = "| Part | Test file | Scenarios |\n|---|---|---|\n"
        rows = ("| `app.py` greeting | `tests/test_app.py` | 1 |\n"
                "| `api/` endpoints | `tests/test_api.py` | 2 |\n"
                "| `app.py` greeting | `tests/test_app2.py` | 1 |\n"
                "| e2e: scenario 1 | `tests/test_app.py` | 1 |\n")
        for name in ("test_app.py", "test_app2.py", "test_api.py", "e2e/test_flow.py"):
            (self.project / "tests" / name).parent.mkdir(parents=True, exist_ok=True)
            (self.project / "tests" / name).write_text("x\n", encoding="utf-8")
        plan.write_text(read(plan).replace(table, table + rows), encoding="utf-8")
        problem = self.items()["P7-09"]["problem"]
        self.assertIn("part `app.py` greeting twice", problem)
        self.assertIn("tests/test_app.py covers both", problem)
        good = ("| `app.py` greeting | `tests/test_app.py` | 1 |\n"
                "| `api/` endpoints | `tests/test_api.py` | 2 |\n"
                "| e2e: scenario 1 | `tests/e2e/test_flow.py` | 1 |\n")
        plan.write_text(read(plan).replace(rows, good), encoding="utf-8")
        self.assertEqual(self.items()["P7-09"]["problem"], "")
        # A map written with the 2.32.19 fourth column still parses.
        plan.write_text(read(plan).replace(table + good, "| Part | Test file | Scenarios | Left to |\n|---|---|---|---|\n"
                                           "| `app.py` greeting | `tests/test_app.py` | 1 | — |\n"), encoding="utf-8")
        self.assertEqual(parts_map.read(self.project)["rows"][0]["files"], ["tests/test_app.py"])

    def test_the_rule_of_2_32_19_is_turned_round(self):
        # B-54: the qa-* skills never repeat a mapped test, not the other way round.
        self.init()
        claude = self.project / "CLAUDE.md"
        old = ("- The plugin's part and e2e tests (the parts map of `loc/TEST-PLAN.md`) never cover what a project "
               "`qa-*` skill checks: two tests of one thing cost twice and drift apart.")
        claude.write_text(read(claude).replace(init_project.overlap_rule(), old), encoding="utf-8")
        self.assertFalse(self.items()["P7-07"]["ok"])
        report = self.init()
        self.assertIn({"path": "CLAUDE.md", "added": ["## Tests: a qa-* skill never checks what the plugin's tests cover"]},
                      report["updated"])
        text = read(claude)
        self.assertNotIn(old, text)
        self.assertEqual(text.count(init_project.overlap_rule()), 1)
        self.assertTrue(self.items()["P7-07"]["ok"])

    def test_open_code_bat_must_update_from_origin_main(self):
        self.init()
        self.fill_frame()
        installer = self.root / "repo" / "opencode-install.bat"
        installer.parent.mkdir()
        installer.write_text("@git pull\n", encoding="utf-8")
        launcher = self.project / "open-code.bat"
        launcher.write_bytes(init_project.OPENCODE_BAT.format(installer=installer).replace("\n", "\r\n").encode())
        self.assertIn("does not build origin/main", self.items()["P7-11"]["problem"])
        shutil.copy(ROOT / "opencode-install.bat", installer)
        self.assertTrue(self.items()["P7-11"]["ok"])
        launcher.write_bytes(b"@git pull\r\n@opencode\r\n")
        self.assertIn("no masterskills block", self.items()["P7-11"]["problem"])
        # A project's own line beside the block is theirs (brainstorm 024 B-01).
        own = init_project.OPENCODE_BAT.format(installer=installer).replace(
            "@call opencode %*", 'start "" node bridge.js\n@call opencode %*')
        launcher.write_bytes(own.replace("\n", "\r\n").encode())
        self.assertTrue(self.items()["P7-11"]["ok"], self.items()["P7-11"])
        launcher.write_bytes(b"@git pull\r\n@opencode\r\n")
        # With this machine's OpenCode build known, loc-init rewrites it.
        source = self.config / "opencode" / "masterskills" / "SOURCE"
        source.parent.mkdir(parents=True)
        source.write_text(str(ROOT) + "\n", encoding="utf-8")
        self.assertIn("this machine's", self.items()["P7-11"]["problem"])
        if sys.platform == "win32":
            self.init()
            self.assertTrue(self.items()["P7-11"]["ok"])

    def test_list_matches_the_reference_for_people(self):
        listed = json.loads(subprocess.run([sys.executable, "-B", str(SCRIPTS / "format_check.py"), "--list"],
                                           capture_output=True, text=True, check=True).stdout)
        reference = read(ROOT / "skills" / "loc-init" / "references" / "format.md")
        rows = re.findall(r"(?m)^\| (P[78]-\d\d) \|[^|]*\| ([^|]+) \|$", reference)
        self.assertEqual([item["id"] for item in listed], [item_id for item_id, _ in rows])
        for item, (_, by) in zip(listed, rows):
            self.assertTrue(by.strip().startswith(item["by"]), (item["id"], by))


class MigrationTest(Project, unittest.TestCase):
    def migrate(self) -> dict:
        return json.loads(self.run_script("migrate.py").stdout)

    def format_6_project(self, frame: bool = True) -> None:
        loc = self.project / "loc"
        (loc / "inbox" / "done").mkdir(parents=True)
        (loc / "VERSION").write_text("6\n", encoding="utf-8")
        (loc / "PRD.md").write_text("# PRD\n\n" + (PRD_FRAME if frame else "## Goal\n\n") +
                                    "\n## Decisions\n\n## Priorities\n\n## Directions\n", encoding="utf-8")
        (self.project / "CLAUDE.md").write_text(
            "# demo\n\n## Commands\n" + (COMMANDS if frame else "") + "\n" + WEIGHED, encoding="utf-8")
        reviewed(self.project)

    def test_6_to_7_maps_nothing_and_changes_no_test(self):
        # AC-40: an empty parts map listing the existing test files as unmapped; no test file changed.
        self.format_6_project()
        tests = {"test_app.py": b"import unittest\r\n", "web/app.test.js": b"test('x', () => {})\n"}
        for name, data in tests.items():
            (self.project / name).parent.mkdir(parents=True, exist_ok=True)
            (self.project / name).write_bytes(data)
        (self.project / "loc" / "TEST-PLAN.md").write_text(
            "# TEST-PLAN\n\n## (a) Layers\n- unit\n\n## (b) What\n\n## (c) x\n\n## (d) x\n\n## (e) Conventions\n- x\n",
            encoding="utf-8")
        out = self.migrate()
        self.assertEqual((out["from"], out["to"], out["failed"]), (6, 8, []))
        self.assertEqual(out["unmapped"], ["test_app.py", "web/app.test.js"])
        for name, data in tests.items():
            self.assertEqual((self.project / name).read_bytes(), data)
        plan = read(self.project / "loc" / "TEST-PLAN.md")
        self.assertIn("## (a) Layers\n- unit\n", plan)
        self.assertIn("\nUnmapped: `test_app.py`, `web/app.test.js`\n", plan)
        self.assertEqual(parts_map.read(self.project)["rows"], [])
        self.assertIn(init_project.overlap_rule(), read(self.project / "CLAUDE.md"))
        self.assertTrue(format_check.check(self.project)["ok"], format_check.failed(format_check.check(self.project)))
        again = self.migrate()
        self.assertEqual((again["from"], again["to"], again["changed"]), (8, 8, []))

    def test_unmet_items_keep_format_6(self):
        self.format_6_project(frame=False)
        out = self.migrate()
        self.assertEqual(out["to"], 6)
        self.assertEqual(read(self.project / "loc" / "VERSION").strip(), "6")
        self.assertTrue(any(line.startswith("P7-02 (loc-init drafting)") for line in out["failed"]), out["failed"])
        self.assertTrue(any(line.startswith("P7-05 (loc-init drafting)") for line in out["failed"]), out["failed"])
        # The script items are done already; filling the frame and migrating again reaches 7.
        self.assertTrue((self.project / "loc" / "review").is_dir())
        self.fill_frame_6()
        self.assertEqual(self.migrate()["to"], 8)

    def fill_frame_6(self) -> None:
        prd = self.project / "loc" / "PRD.md"
        prd.write_text(read(prd).replace("## Goal\n\n", PRD_FRAME + "\n", 1), encoding="utf-8")
        claude = self.project / "CLAUDE.md"
        claude.write_text(read(claude).replace("## Commands\n", "## Commands\n" + COMMANDS, 1), encoding="utf-8")

    def test_old_flow_leftovers_are_stopped(self):
        self.format_6_project()
        inbox = self.project / "loc" / "inbox"
        (inbox / "005-plan-1-easy-x.md").write_text(
            "# 005 — X\n\n**Status:** open\n\n### M1 — x\n**Criteria:**\n- K1: x → `t.py::t`\n", encoding="utf-8")
        state = self.project / "loc" / "state"
        state.mkdir(exist_ok=True)
        (state / "005.json").write_text(json.dumps({"phase": "milestones", "gates": {"final-review": {}}}),
                                        encoding="utf-8")
        out = self.migrate()
        self.assertEqual(out["to"], 8, out["failed"])
        self.assertEqual(out["rework"], ["005-plan-1-easy-x.md"])
        self.assertEqual(out["stopped"], [["005.json", "005.format6.json"]])
        self.assertIn("**Status:** needs rework", read(inbox / "005-plan-1-easy-x.md"))

    def test_every_older_format_reaches_8(self):
        # B-53: a project of any earlier format, frame filled and reviewed, ends in the current format.
        for start in range(1, 7):
            with self.subTest(start=start):
                project = self.root / f"from-{start}"
                project.mkdir()
                subprocess.run(["git", "init", "-q"], cwd=project, check=True)
                loc = project / "loc"
                (loc / "inbox" / "done").mkdir(parents=True)
                if start > 1:
                    (loc / "VERSION").write_text(f"{start}\n", encoding="utf-8")
                headings = "## Decisions\n\n## Priorities\n\n" if start >= 4 else ""
                (loc / "PRD.md").write_text(f"# PRD\n\n{PRD_FRAME}\n{headings}## Directions\n", encoding="utf-8")
                (project / "CLAUDE.md").write_text(f"# demo\n\n## Commands\n{COMMANDS}\n{WEIGHED}", encoding="utf-8")
                (project / "test_app.py").write_text("import unittest\n", encoding="utf-8")
                reviewed(project)
                out = json.loads(subprocess.run(
                    [sys.executable, "-B", str(SCRIPTS / "migrate.py"), "--project", str(project)],
                    capture_output=True, text=True, encoding="utf-8", env=os.environ.copy()).stdout)
                self.assertEqual((out["from"], out["to"], out["failed"]), (start, 8, []))
                result = format_check.check(project)
                self.assertTrue(result["ok"], format_check.failed(result))


class PartsMapTest(Project, unittest.TestCase):
    def test_add_unmapped_keeps_rows_and_line_endings(self):
        self.init()
        plan = self.project / "loc" / "TEST-PLAN.md"
        table = "| Part | Test file | Scenarios |\n|---|---|---|\n"
        text = read(plan).replace(table, table + "| `app.py` | `tests/test_app.py` | 1 |\n")
        plan.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
        for name in ("tests/test_app.py", "tests/test_store.py", "src/store.spec.ts", "src/store.ts"):
            (self.project / name).parent.mkdir(parents=True, exist_ok=True)
            (self.project / name).write_text("x\n", encoding="utf-8")
        self.assertEqual(parts_map.add_unmapped(self.project), ["src/store.spec.ts", "tests/test_store.py"])
        data = plan.read_bytes()
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""))
        self.assertIn(b"\r\nUnmapped: `src/store.spec.ts`, `tests/test_store.py`\r\n", data)
        self.assertEqual(parts_map.add_unmapped(self.project), [])
        self.assertEqual(plan.read_bytes(), data)
        self.assertEqual(parts_map.read(self.project)["rows"][0]["files"], ["tests/test_app.py"])

    def mapped(self, *rows: str, unmapped: str = "none", files: tuple = ()) -> Path:
        """A project with these `files` whose parts map has these rows and this `Unmapped:` line."""
        self.init()
        for name in files:
            (self.project / name).parent.mkdir(parents=True, exist_ok=True)
            (self.project / name).write_text("x\n", encoding="utf-8")
        plan = self.project / "loc" / "TEST-PLAN.md"
        text = parts_map.SECTION.sub(lambda _: "", read(plan)).rstrip("\n")
        plan.write_text("\n".join([text, "", "## (f) Parts map", "", "| Part | Test file | Scenarios |", "|---|---|---|",
                                   *rows, "", f"Unmapped: {unmapped}", ""]), encoding="utf-8")
        return plan

    def strict(self) -> tuple:
        out = subprocess.run([sys.executable, "-B", str(SCRIPTS / "parts_map.py"), "--project", str(self.project), "--check"],
                             capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.stderr, "")
        return out.returncode, json.loads(out.stdout)

    APP, STORE = "| `app.py` | `tests/test_app.py` | 1 |", "| `store.py` | `tests/test_store.py` | 1 |"

    def test_a_complete_map_passes_the_strict_check(self):  # 035 B-25
        self.mapped(self.APP, self.STORE, files=("tests/test_app.py", "tests/test_store.py"))
        code, data = self.strict()
        self.assertEqual((code, data["ok"]), (0, True))
        self.assertEqual([data[name] for name in ("new", "stale", "duplicates", "owners", "unmapped")], [[]] * 5)

    def test_the_strict_check_names_each_defect(self):  # 035 B-25
        both = ("tests/test_app.py", "tests/test_store.py")
        for name, rows, unmapped, files, found in (
                ("a row's file is gone", (self.APP, self.STORE), "none", both[:1], {"stale": ["tests/test_store.py"]}),
                ("an unmapped file is gone", (self.APP,), "`tests/test_gone.py`", both[:1],
                 {"stale": ["tests/test_gone.py"], "unmapped": ["tests/test_gone.py"]}),
                ("a file nobody named", (self.APP,), "none", both, {"new": ["tests/test_store.py"]}),
                ("still unmapped", (self.APP,), "`tests/test_store.py`", both, {"unmapped": ["tests/test_store.py"]}),
                ("one part twice", (self.APP, self.STORE.replace("store.py`", "app.py`", 1)), "none", both,
                 {"duplicates": ["part `app.py` twice"]}),
                ("one file twice", (self.APP, self.STORE.replace("test_store", "test_app")), "none", both[:1],
                 {"duplicates": ["tests/test_app.py covers both `app.py` and `store.py`"]}),
                ("mapped and unmapped", (self.APP,), "`tests/test_app.py`", both[:1],
                 {"duplicates": ["tests/test_app.py is mapped and unmapped"], "unmapped": ["tests/test_app.py"]}),
                ("unmapped twice", (self.APP,), "`tests/test_store.py`, `tests/test_store.py`", both,
                 {"duplicates": ["tests/test_store.py is unmapped twice"], "unmapped": ["tests/test_store.py"] * 2}),
                ("a part without a test", (self.APP, "| `store.py` | — | 1 |"), "none", both[:1],
                 {"owners": ["part `store.py` has 0 test files, not one"]}),
                ("a test of itself", ("| `tests/test_app.py` | `tests/test_app.py` | 1 |",), "none", both[:1],
                 {"owners": ["tests/test_app.py is a part and a test file"]})):
            with self.subTest(name):
                for file in both:
                    (self.project / file).unlink(missing_ok=True)
                self.mapped(*rows, unmapped=unmapped, files=files)
                code, data = self.strict()
                self.assertEqual((code, data["ok"]), (1, False))
                self.assertEqual({key: data[key] for key in ("new", "stale", "duplicates", "owners", "unmapped") if data[key]}, found)

    def test_a_project_with_no_suite_or_no_map_has_no_complete_map(self):  # 035 B-25
        self.init()
        self.assertEqual(self.strict()[1]["ok"], True, "no suite: nothing to map")
        (self.project / "loc" / "TEST-PLAN.md").unlink()
        code, data = self.strict()
        self.assertEqual((code, data["ok"], data["present"]), (1, False, False))

    def test_product_code_named_like_a_test_is_a_part(self):  # 035 B-25
        plan = self.mapped("| `scripts/test_copies.py` | `tests/test_test_copies.py` | 1 |",
                           files=("scripts/test_copies.py", "tests/test_test_copies.py"))
        code, data = self.strict()
        self.assertEqual((code, data["files"], data["new"]), (0, ["tests/test_test_copies.py"], []))
        self.assertTrue(self.items()["P7-08"]["ok"])
        self.assertEqual(parts_map.add_unmapped(self.project), [])
        self.assertIn("Unmapped: none\n", read(plan))

    def test_the_format_check_sees_what_is_gone_but_lets_unmapped_files_be(self):  # 035 B-25
        files = ("tests/test_app.py", "tests/test_store.py")
        plan = self.mapped(self.APP, unmapped="`tests/test_store.py`", files=files)
        self.assertTrue(self.items()["P7-08"]["ok"] and self.items()["P7-09"]["ok"])
        text = read(plan)
        plan.write_text(text.replace("Unmapped: ", "Unmapped: `tests/test_gone.py`, "), encoding="utf-8")
        self.assertEqual(self.items()["P7-08"]["problem"], "unmapped files that are not there: tests/test_gone.py")
        plan.write_bytes(read(plan).replace("\n", "\r\n").encode("utf-8"))
        self.init()  # the script keeps this line, so it repairs it
        self.assertEqual(plan.read_bytes(), text.replace("\n", "\r\n").encode("utf-8"))
        (self.project / "tests" / "test_app.py").unlink()
        self.assertEqual(self.items()["P7-09"]["problem"], "test files that are not there: tests/test_app.py")
        # Only a plan's QA step takes a row away, and no plan runs before the migration: it must not wait for one.
        migrating = {item["id"]: item for item in format_check.check(self.project, migrating=True)["items"]}
        self.assertTrue(migrating["P7-09"]["ok"])

    def test_a_row_may_name_a_directory_or_a_pattern_of_an_older_map(self):  # 035 B-25
        self.mapped("| `app.py` | `tests/app/` | 1 |", "| `store.py` | `tests/store/*.py` | 1 |", "| `x.py` | `tests/x/*.py` | 1 |",
                    files=("tests/app/a.py", "tests/store/b.py"))
        self.assertEqual(self.strict()[1]["stale"], ["tests/x/*.py"])

    def test_a_project_without_tests_has_no_suite_yet(self):
        self.init()
        self.assertEqual(parts_map.read(self.project)["unmapped"], [])
        self.assertIn("Unmapped: none yet (no test suite)", read(self.project / "loc" / "TEST-PLAN.md"))

    def test_a_test_file_with_a_polish_name_is_listed_by_its_name(self):
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True)
        (self.project / "tests").mkdir(exist_ok=True)
        (self.project / "tests" / "test_żółw.py").write_text("", encoding="utf-8")
        self.assertIn("tests/test_żółw.py", parts_map.test_files(self.project))


class TextTest(unittest.TestCase):
    def test_qa_follows_the_parts_map(self):
        # AC-15, AC-35, B-54: one file per part; 024 B-34: an e2e test of each change enters the e2e plan;
        # the tests are the base and a qa-* check that repeats one is reported, never the test dropped.
        skill = read(ROOT / "skills" / "loc-qa" / "SKILL.md")
        self.assertIn("`references/parts.md`", skill)
        parts = read(ROOT / "skills" / "loc-qa" / "references" / "parts.md")
        for phrase in ("Never add a second file for the part", "**E2e tests of each change.**",
                       "so the e2e set grows plan by plan", "the tests are the base",
                       "scripts/parts_map.py"):
            self.assertIn(phrase, parts)
        self.assertNotIn("Left to", parts)
        self.assertIn("**OVERLAP**", skill)
        self.assertIn("step 8 never changes it", skill)
        self.assertIn("remove the check from the skill, keep the test", skill)
        self.assertNotIn("One e2e test per PRD scenario", parts)

    def test_templates_carry_the_map_and_the_rule(self):
        plan = read(ROOT / "templates" / "loc" / "TEST-PLAN.md")
        self.assertIn("## (f) Parts map", plan)
        self.assertNotIn("does not\nedit it", plan)
        self.assertNotIn("Left to", plan)
        self.assertIn("- A project `qa-*` skill never checks what the plugin's part and e2e tests", init_project.overlap_rule())

    def test_frame_asks_for_a_test_command_only(self):
        # Issue #61: no milestone runs a fast layer, so the frame no longer asks for one.
        frame = read(ROOT / "skills" / "loc-init" / "references" / "frame.md")
        self.assertNotIn("Fast tests", frame)
        draft = read(ROOT / "skills" / "loc-init" / "references" / "draft.md")
        self.assertNotIn("Fast tests", draft)
        self.assertIn("- **Test command**:", draft)
        self.assertIn("runs the migration again", frame)
        self.assertIn("scripts/migrate.py`", draft)


if __name__ == "__main__":
    unittest.main()
