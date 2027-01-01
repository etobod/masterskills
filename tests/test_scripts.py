"""Tests for the scripts that create and read the project's `loc/` files."""

import json
import os
import subprocess
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from migrate import FORMAT  # noqa: E402  the current loc/ format
import init_project  # noqa: E402
# Scratch projects stay inside the repository (nothing is written outside it), in an ignored directory.
SCRATCH = ROOT / "tmp" / "scratch" / "tests"


def scratch_dir(test: unittest.TestCase) -> Path:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(dir=SCRATCH))
    test.addCleanup(shutil.rmtree, path, True)
    return path


def needs_shell(command: str, variable: str = ""):
    """Skip a test by name when the shell it runs is not there; a shell that is there and fails fails the test."""
    found = shutil.which(command) or (variable and os.environ.get(variable))
    return unittest.skipUnless(found, f"`{command}` is not on PATH" + (f" and {variable} is not set" if variable else "")
                               + ": on Windows put Git's `bin` and `usr\\bin` there")


def run(script: str, *args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / script), *args], cwd=cwd,
                          capture_output=True, text=True, encoding="utf-8")


PROJECT_BRAINSTORM = ("# 001 — The project\n\n**Status:** closed\n\n## Topic\nA greeting service.\n\n## Project\n"
                      "- **For:** greets visitors in their language\n- **Users:** visitors open the page\n"
                      "- **Stands on:** never fails\n- **Built with:** Python\n"
                      "- **First:** a greeting; a test shows it\n\n## Notes\n")


def describe_project(project: Path) -> None:
    """A complete project brainstorm, so `init_project.py --setup` sets a new project up (024 B-11)."""
    done = project / "loc" / "inbox" / "done"
    done.mkdir(parents=True, exist_ok=True)
    (done / "001-U-brainstorm-project.md").write_text(PROJECT_BRAINSTORM, encoding="utf-8")


def setup(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    describe_project(cwd)
    return run("init_project.py", "--project", ".", "--setup", *args, cwd=cwd)


class InitProjectTest(unittest.TestCase):
    def setUp(self):
        self.project = scratch_dir(self)
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True)

    def test_the_plugin_skill_list_is_the_skills_folder(self):
        self.assertEqual(sorted(init_project.PLUGIN_SKILLS), sorted(p.name for p in (ROOT / "skills").iterdir() if p.is_dir()))

    def test_every_template_is_in_git(self):
        # The repository ignores `loc/`, which also matches `templates/loc/`: a new template left
        # untracked is missing from the installed plugin, and init_project.py fails on it.
        tracked = set(subprocess.run(["git", "ls-files", "templates"], cwd=ROOT, capture_output=True,
                                     text=True, check=True).stdout.splitlines())
        on_disk = {p.relative_to(ROOT).as_posix() for p in (ROOT / "templates").rglob("*")
                   if p.is_file() and "__pycache__" not in p.parts}
        self.assertEqual(sorted(on_disk - tracked), [])

    def test_creates_loc_and_one_ignore_line_idempotently(self):
        first = json.loads(setup(self.project).stdout)
        second = json.loads(setup(self.project).stdout)
        for rel in ("loc/inbox/done", "loc/PRD.md", "loc/PATTERNS.md", "loc/MEMORY.md", "loc/moves.md"):
            self.assertTrue((self.project / rel).exists(), rel)
        self.assertFalse((self.project / "inbox").exists())
        self.assertFalse((self.project / "docs").exists())
        lines = (self.project / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines.count("loc/"), 1)
        self.assertIn(".gitignore", first["created"])
        self.assertEqual(second["created"] + second["updated"], [])

    def test_new_loc_gets_the_current_format_and_an_old_one_does_not(self):
        setup(self.project)
        self.assertEqual((self.project / "loc" / "VERSION").read_text(encoding="utf-8").strip(), str(FORMAT))
        old = scratch_dir(self)
        subprocess.run(["git", "init", "-q"], cwd=old, check=True)
        (old / "loc" / "inbox").mkdir(parents=True)
        (old / "loc" / "MEMORY.md").write_text("# Memory\n", encoding="utf-8")
        setup(old)
        self.assertFalse((old / "loc" / "VERSION").exists())

    def test_test_plan_comes_with_an_empty_parts_map(self):
        # Format 7 (022 B-48): the parts map exists from the start; loc-qa fills it.
        setup(self.project)
        plan = (self.project / "loc" / "TEST-PLAN.md").read_text(encoding="utf-8")
        self.assertIn("## (f) Parts map", plan)
        self.assertIn("\nUnmapped: none yet (no test suite)\n", plan)
        self.assertIn("## Project-specific workflow", (self.project / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_diagrams_have_a_kept_and_a_tmp_directory(self):
        setup(self.project)
        self.assertTrue((self.project / "loc" / "diagrams" / "tmp").is_dir())
        self.assertIn("## Diagrams", (self.project / "CLAUDE.md").read_text(encoding="utf-8"))
        root = Path(__file__).resolve().parent.parent
        orchestrate = (root / "skills" / "loc-orchestrate" / "references" / "run.md").read_text(encoding="utf-8")
        self.assertNotIn("loc-diagram", orchestrate)  # 024 B-52: a diagram only on request

    def test_reports_the_empty_sections_a_brainstorm_may_fill(self):
        fresh = json.loads(setup(self.project).stdout)["empty"]
        self.assertEqual(fresh["loc/PRD.md"], ["Goal", "Core idea", "Scenarios"])
        self.assertIn("Commands", fresh["CLAUDE.md"])
        self.assertIn("Limits", fresh["CLAUDE.md"])
        claude = self.project / "CLAUDE.md"
        text = claude.read_text(encoding="utf-8").replace("## Limits\n", "## Limits\nNo cloud services.\n")
        claude.write_text(text, encoding="utf-8")
        prd = self.project / "loc" / "PRD.md"
        prd.write_text(prd.read_text(encoding="utf-8").replace(
            "## Goal\n", "## Goal\nA diary that stays offline.\n"), encoding="utf-8")
        before = {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file() and ".git" not in p.parts}
        again = json.loads(setup(self.project).stdout)["empty"]
        self.assertNotIn("Limits", again["CLAUDE.md"])
        self.assertIn("Commands", again["CLAUDE.md"])
        self.assertEqual(again["loc/PRD.md"], ["Core idea", "Scenarios"])
        after = {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file() and ".git" not in p.parts}
        self.assertEqual(before, after)

    def test_claude_md_starts_with_the_ban_on_guessing(self):  # 033 B-65
        ban = "**DO NOT GUESS ANYTHING.**"
        setup(self.project)
        claude = self.project / "CLAUDE.md"
        self.assertTrue(claude.read_text(encoding="utf-8").split("\n\n")[1].startswith(ban))
        for old, start in (("# App\r\nAn app.\r\n", "# App\r\n\r\n" + ban), ("An app.\n\n## Commands\nx\n", ban),
                           ("\ufeff# App\n\nAn app.\n", "\ufeff# App\n\n" + ban)):
            with self.subTest(old=old):
                claude.write_bytes(old.encode("utf-8"))
                setup(self.project)
                once = claude.read_bytes()
                text = once.decode("utf-8")
                self.assertTrue(text.startswith(start), text[:80])
                self.assertIn("An app.", text)
                setup(self.project)
                self.assertEqual(claude.read_bytes(), once)

    def test_check_reports_without_writing(self):
        setup(self.project)
        claude = self.project / "CLAUDE.md"
        text = claude.read_text(encoding="utf-8").replace("## Limits\n", "## Limits\nJeden plik, zero zależności.\n")
        text = text.replace("## Invariants\n", "## Invariants\n- One file only.\n")
        claude.write_text(text, encoding="utf-8")
        before = {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file() and ".git" not in p.parts}
        out = run("init_project.py", "--project", ".", "--check", cwd=self.project)
        self.assertEqual(out.returncode, 0, out.stderr)
        result = json.loads(out.stdout)
        self.assertIn("Goal", result["empty"]["loc/PRD.md"])
        self.assertEqual(result["not_english"], ["Limits"])
        self.assertNotIn("created", result)
        after = {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file() and ".git" not in p.parts}
        self.assertEqual(before, after)

    def test_check_reports_a_missing_prd_section(self):
        setup(self.project)
        prd = self.project / "loc" / "PRD.md"
        prd.write_text("# PRD\n\n## Goal\nA diary.\n\n## Core idea\n- Offline.\n\n## Directions\n", encoding="utf-8")
        before = prd.read_bytes()
        result = json.loads(run("init_project.py", "--project", ".", "--check", cwd=self.project).stdout)
        self.assertEqual(result["empty"]["loc/PRD.md"], ["Scenarios"])
        self.assertEqual(prd.read_bytes(), before)

    def test_git_sees_nothing_from_loc(self):
        setup(self.project)
        status = subprocess.run(["git", "status", "--short", "--untracked-files=all"], cwd=self.project,
                                capture_output=True, text=True, check=True).stdout
        self.assertNotIn("loc/", status)


class NewProjectTest(unittest.TestCase):
    """024 B-11, B-12, B-17: a new project starts with its brainstorm; setup waits for its five lines."""

    def setUp(self):
        self.project = scratch_dir(self)
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True)

    def init(self, *args: str) -> subprocess.CompletedProcess:
        return run("init_project.py", "--project", ".", *args, cwd=self.project)

    def files(self) -> list:
        return sorted(p.relative_to(self.project).as_posix() for p in self.project.rglob("*") if ".git" not in p.parts)

    def test_a_new_project_gets_only_its_brainstorm(self):
        report = json.loads(self.init().stdout)
        self.assertEqual(report["stage"], "brainstorm")
        self.assertEqual(report["brainstorm"], "loc/inbox/001-U-brainstorm-project.md")
        self.assertEqual(len(report["missing"]), 5)
        self.assertEqual(self.files(), ["loc", "loc/inbox", "loc/inbox/001-U-brainstorm-project.md", "loc/inbox/done",
                                        "loc/state", "loc/state/init.json"])
        text = (self.project / report["brainstorm"]).read_text(encoding="utf-8")
        self.assertIn("## Project\n- **For:** <", text)
        self.assertLess(text.index("## User's section"), text.index("## Topic"))  # 024 B-20, AC-14
        again = json.loads(self.init().stdout)
        self.assertEqual(again["brainstorm"], report["brainstorm"])
        self.assertEqual(again["created"], [])

    def test_setup_waits_for_every_project_line(self):
        brainstorm = self.project / json.loads(self.init().stdout)["brainstorm"]
        text = brainstorm.read_text(encoding="utf-8")
        filled = text.replace("- **For:** <what the project is for>", "- **For:** a private diary")
        brainstorm.write_text(filled, encoding="utf-8")
        refused = self.init("--setup")
        self.assertEqual(refused.returncode, 1)
        result = json.loads(refused.stdout)
        self.assertEqual(result["error"], "brainstorm-incomplete")
        self.assertNotIn("what the project is for", result["missing"])
        self.assertEqual(len(result["missing"]), 4)
        self.assertFalse((self.project / "CLAUDE.md").exists())
        for key, what in init_project.PROJECT_LINES[1:]:
            filled = filled.replace(f"- **{key}:** <{what}>", f"- **{key}:** written")
        brainstorm.write_text(filled, encoding="utf-8")
        done = self.init("--setup")
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertTrue((self.project / "loc" / "PRD.md").is_file())
        self.assertEqual((self.project / "loc" / "VERSION").read_text(encoding="utf-8").strip(), str(FORMAT))

    def test_a_new_project_is_not_migrated(self):
        self.init()
        report = json.loads(run("migrate.py", "--project", ".", cwd=self.project).stdout)
        self.assertEqual((report["from"], report["changed"]), (None, []))
        self.assertEqual(self.files(), ["loc", "loc/inbox", "loc/inbox/001-U-brainstorm-project.md", "loc/inbox/done",
                                        "loc/state", "loc/state/init.json"])

    def test_scratch_files_do_not_make_a_new_project_an_old_one(self):
        # A diagram or a draft in loc/tmp/ before the setup: still new, so nothing is migrated or created.
        self.init()
        (self.project / "loc" / "tmp").mkdir()
        (self.project / "loc" / "tmp" / "notes.md").write_text("x", encoding="utf-8")
        before = self.files()
        report = json.loads(run("migrate.py", "--project", ".", cwd=self.project).stdout)
        self.assertEqual((report["from"], report["changed"]), (None, []))
        self.assertEqual(self.files(), before)

    def test_a_set_up_project_needs_no_setup_flag(self):
        (self.project / "loc").mkdir()
        (self.project / "loc" / "PRD.md").write_text("# PRD\n\n## Goal\n", encoding="utf-8")
        report = json.loads(self.init().stdout)
        self.assertNotIn("stage", report)
        self.assertTrue((self.project / "CLAUDE.md").is_file())


class NextNumberTest(unittest.TestCase):
    def test_numbers_across_inbox_and_done_and_creates_the_file(self):
        project = scratch_dir(self)
        (project / "loc" / "inbox" / "done").mkdir(parents=True)
        (project / "loc" / "inbox" / "done" / "004-plan-a.md").write_text("x", encoding="utf-8")
        out = run("next_number.py", "--project", ".", "--type", "deferred", "--slug", "later", "--title", "Later",
                  "--source", "test", "--by", "loc-qa", cwd=project)
        result = json.loads(out.stdout)
        self.assertEqual(result["number"], "005")
        self.assertEqual(result["path"], "loc/inbox/005-deferred-later.md")
        self.assertTrue((project / result["path"]).is_file())

    def test_question_has_english_headings_and_old_types_are_rejected(self):
        project = scratch_dir(self)
        out = run("next_number.py", "--project", ".", "--type", "question", "--slug", "colour", "--title", "Colour",
                  "--source", "test", "--by", "loc-planning", cwd=project)
        text = (project / json.loads(out.stdout)["path"]).read_text(encoding="utf-8")
        for heading in ("**Type:** question", "## Question", "## Options", "## Resolution"):
            self.assertIn(heading, text)
        self.assertNotIn("## Interim", text)
        old = run("next_number.py", "--project", ".", "--type", "pytanie", "--slug", "x", "--title", "X",
                  "--source", "test", cwd=project)
        self.assertNotEqual(old.returncode, 0)

    def test_question_names_who_recommends(self):
        project = scratch_dir(self)
        base = ("next_number.py", "--project", ".", "--slug", "x", "--title", "X", "--source", "test")
        out = run(*base, "--type", "question", cwd=project)
        self.assertNotEqual(out.returncode, 0)
        self.assertFalse((project / "loc" / "inbox").exists() and any((project / "loc" / "inbox").iterdir()))
        out = run(*base, "--type", "question", "--by", "architect (Triage)", cwd=project)
        text = (project / json.loads(out.stdout)["path"]).read_text(encoding="utf-8")
        self.assertIn("**Recommended by:** architect (Triage)\n", text)
        self.assertNotIn("**Created by:**", text)

    def test_stuck_shows_the_verdict_first(self):
        text = (ROOT / "templates" / "loc" / "inbox" / "stuck.md").read_text(encoding="utf-8")
        self.assertLess(text.index("**Architect (Triage):** plan"), text.index("\n## "))
        self.assertLess(text.index("## Left after round 6"), text.index("### What remains"))

    def test_every_file_names_its_author(self):
        project = scratch_dir(self)
        base = ("next_number.py", "--project", ".", "--title", "X", "--source", "test")
        out = run(*base, "--type", "deferred", "--slug", "x", cwd=project)
        self.assertNotEqual(out.returncode, 0)
        self.assertFalse((project / "loc" / "inbox").exists() and any((project / "loc" / "inbox").iterdir()))
        for kind in ("brainstorm", "plan", "deferred", "review", "stuck"):
            out = run(*base, "--type", kind, "--slug", kind, "--by", "loc-orchestrate", cwd=project)
            self.assertEqual(out.returncode, 0, out.stderr)
            text = (project / json.loads(out.stdout)["path"]).read_text(encoding="utf-8")
            self.assertIn("**Created by:** loc-orchestrate\n", text, kind)

    def test_slug_defaults_to_the_title(self):
        # Skills give `--title` alone for some files; the file name is made from it.
        project = scratch_dir(self)
        out = run("next_number.py", "--project", ".", "--type", "question", "--title", "Decision D-03: cache size",
                  "--source", "test", "--by", "architect (Challenge)", cwd=project)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)["path"], "loc/inbox/001-U-question-decision-d-03-cache-size.md")

    def test_deferred_sections_from_options(self):
        project = scratch_dir(self)
        out = run("next_number.py", "--project", ".", "--type", "deferred", "--slug", "ui check",
                  "--title", "UI check", "--source", "loc-qa 008",
                  "--what", "Open the page: the overlay toggles", "--why", "user (deferrable)",
                  "--when", "next time the page is opened", "--by", "loc-qa", cwd=project)
        text = (project / json.loads(out.stdout)["path"]).read_text(encoding="utf-8")
        self.assertIn("## What was deferred\nOpen the page: the overlay toggles\n", text)
        self.assertIn("## Why not now\nuser (deferrable)\n", text)
        self.assertIn("## When to return\nnext time the page is opened\n", text)
        self.assertNotIn("<the work to do", text)
        self.assertIn("## Resolution\n<empty until handled", text)

    def test_section_option_needs_the_section(self):
        project = scratch_dir(self)
        out = run("next_number.py", "--project", ".", "--type", "question", "--slug", "x", "--title", "X",
                  "--what", "something", cwd=project)
        self.assertNotEqual(out.returncode, 0)
        self.assertFalse((project / "loc" / "inbox").exists() and any((project / "loc" / "inbox").iterdir()))


class ReviewDiffTest(unittest.TestCase):
    def test_review_without_commits(self):
        project = scratch_dir(self)
        subprocess.run(["git", "init", "-q"], cwd=project, check=True)
        (project / "app.js").write_text("const x = 1;\n", encoding="utf-8")
        (project / "loc").mkdir()
        (project / "loc" / "notes.md").write_text("x\n", encoding="utf-8")
        out = run("review_diff.py", "--project", ".", "--from", "HEAD", "--out", "loc/review/x.diff", cwd=project)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        result = json.loads(out.stdout)
        self.assertEqual(result["files"], ["app.js"])
        self.assertIn("+const x = 1;", (project / "loc" / "review" / "x.diff").read_text(encoding="utf-8"))

    def test_a_file_not_in_utf8_still_gives_a_diff(self):
        # git prints the file's own bytes; strict UTF-8 decoding left the review with no diff.
        project = scratch_dir(self)
        subprocess.run(["git", "init", "-q"], cwd=project, check=True)
        (project / "old.txt").write_bytes("zażółć\n".encode("cp1250"))
        out = run("review_diff.py", "--project", ".", "--from", "HEAD", "--out", "loc/review/x.diff", cwd=project)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(json.loads(out.stdout)["files"], ["old.txt"])


@unittest.skipUnless(sys.platform == "win32", "launchers are .bat files")
class LauncherTest(unittest.TestCase):
    """loc-init leaves a launcher for the tool that ran it, and never touches an existing one."""
    SESSION = "4850f8d8-961b-41b6-af2d-aa21b2b73f24"

    def setUp(self):
        self.project = scratch_dir(self)
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True)
        # An empty config home: whether this machine has OpenCode must not change the result.
        self.config = scratch_dir(self)

    def init(self, *args: str, scripts: Path = ROOT / "scripts") -> dict:
        env = {**os.environ, "XDG_CONFIG_HOME": str(self.config)}
        describe_project(self.project)
        out = subprocess.run([sys.executable, "-B", str(scripts / "init_project.py"), "--project", ".", "--setup", *args],
                             cwd=self.project, capture_output=True, text=True, encoding="utf-8", env=env)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_claude_bat_resumes_the_session(self):
        report = self.init("--session", self.SESSION)
        self.assertIn("claude.bat", report["created"])
        data = (self.project / "claude.bat").read_bytes()
        self.assertIn(b"\r\n", data)
        self.assertIn(f"--resume {self.SESSION}".encode(), data)
        # In its own directory `claude` is this very file: the launcher must name claude.exe.
        self.assertNotIn(b'"CLAUDE=claude"', data)
        self.assertIn(b"where claude.exe", data)
        self.assertFalse((self.project / "open-code.bat").exists())
        # The session id belongs to this machine: the launcher stays out of git, once.
        ignored = (self.project / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertEqual(ignored.count("claude.bat"), 1)
        self.assertNotIn("open-code.bat", ignored)
        again = self.init("--session", "11111111-2222-3333-4444-555555555555")
        self.assertIn("claude.bat", again["existing"])
        self.assertEqual((self.project / "claude.bat").read_bytes(), data)

    def test_claude_bat_repairs_the_old_launcher(self):
        broken = "\r\n".join([
            "@rem Resumes the Claude Code session in which loc-init ran.",
            '@cd /d "%~dp0"',
            '@set "CLAUDE=claude"',
            r'@where claude >nul 2>nul || set "CLAUDE=%USERPROFILE%\.local\bin\claude.exe"',
            '@"%CLAUDE%" --resume abc-1 %*',
            "@exit /b %ERRORLEVEL%",
            ""])
        (self.project / "claude.bat").write_bytes(broken.encode("utf-8"))
        report = self.init("--session", self.SESSION)
        data = (self.project / "claude.bat").read_bytes()
        self.assertIn("claude.bat", [item["path"] for item in report["updated"]])
        self.assertIn(b"--resume abc-1 %*", data)
        self.assertIn(b"where claude.exe", data)
        self.assertNotIn(b'"CLAUDE=claude"', data)
        # A launcher the user had is theirs: it is never put into .gitignore.
        self.assertNotIn("claude.bat", (self.project / ".gitignore").read_text(encoding="utf-8"))
        own = b"@claude --resume mine\r\n"
        (self.project / "claude.bat").write_bytes(own)
        self.assertIn("claude.bat", self.init("--session", self.SESSION)["existing"])
        self.assertEqual((self.project / "claude.bat").read_bytes(), own)

    def test_claude_bat_needs_a_session(self):
        report = self.init()
        self.assertFalse((self.project / "claude.bat").exists())
        self.assertIn("claude.bat", [item["path"] for item in report["skipped"]])

    def test_claude_also_leaves_open_code_bat(self):
        """With the OpenCode build installed, Claude Code's loc-init leaves both launchers."""
        source = self.config / "opencode" / "masterskills" / "SOURCE"
        source.parent.mkdir(parents=True)
        source.write_text(str(ROOT) + "\n", encoding="utf-8")
        report = self.init("--session", self.SESSION)
        self.assertIn("claude.bat", report["created"])
        self.assertIn("open-code.bat", report["created"])
        self.assertIn(f'call "{ROOT / "opencode-install.bat"}"', (self.project / "open-code.bat").read_text(encoding="utf-8"))
        # Any other open-code.bat gets the block: it must update from origin/main (format 7, P7-11).
        (self.project / "open-code.bat").write_bytes(b"@git pull\r\n@opencode\r\n")
        report = self.init("--session", self.SESSION)
        self.assertIn("open-code.bat", [item["path"] for item in report["updated"]])
        self.assertIn(f'call "{ROOT / "opencode-install.bat"}"', (self.project / "open-code.bat").read_text(encoding="utf-8"))
        source.write_text(str(self.config) + "\n", encoding="utf-8")  # no installer there
        (self.project / "open-code.bat").unlink()
        self.assertNotIn("open-code.bat", self.init("--session", self.SESSION)["created"])

    def test_open_code_bat_is_upgraded_not_renewed(self):  # brainstorm 024 AC-01
        source = self.config / "opencode" / "masterskills" / "SOURCE"
        source.parent.mkdir(parents=True)
        source.write_text(str(ROOT) + "\n", encoding="utf-8")
        fresh = init_project.opencode_launcher()
        launcher = self.project / "open-code.bat"
        old = ('@rem Updates masterskills for OpenCode, then starts OpenCode in this project.\n'
               '@cd /d "%~dp0"\n@call "C:/old/place/opencode-install.bat"\n@cd /d "%~dp0"\n'
               'start "" node bridge.js\n@call opencode %*\n@exit /b %ERRORLEVEL%\n')
        for before in (old, fresh.replace("@call opencode %*", 'start "" node bridge.js\n@call opencode %*')
                       .replace(str(ROOT / "opencode-install.bat"), "C:/old/place/opencode-install.bat")):
            with self.subTest(markers=init_project.BEGIN in before):
                launcher.write_bytes(before.replace("\n", "\r\n").encode())
                report = self.init("--session", self.SESSION)
                self.assertIn("open-code.bat", [item["path"] for item in report["updated"]])
                after = launcher.read_bytes().decode("utf-8").replace("\r\n", "\n")
                self.assertEqual(after, fresh.replace("@call opencode %*", 'start "" node bridge.js\n@call opencode %*'))
        # A launcher with no line of its own becomes exactly the template.
        launcher.write_bytes(old.replace('start "" node bridge.js\n', "").replace("\n", "\r\n").encode())
        self.init("--session", self.SESSION)
        self.assertEqual(launcher.read_bytes().decode("utf-8").replace("\r\n", "\n"), fresh)
        # Already current: left alone.
        self.assertIn("open-code.bat", self.init("--session", self.SESSION)["existing"])

    def test_open_code_bat_updates_the_plugin(self):
        build = scratch_dir(self)
        subprocess.run([sys.executable, "-B", str(ROOT / "opencode" / "build.py"), "--out", str(build)],
                       check=True, capture_output=True)
        report = self.init("--session", "${CLAUDE_SESSION_ID}", scripts=build / "masterskills" / "scripts")
        self.assertIn("open-code.bat", report["created"])
        self.assertFalse((self.project / "claude.bat").exists())
        text = (self.project / "open-code.bat").read_text(encoding="utf-8")
        self.assertIn(f'call "{ROOT / "opencode-install.bat"}"', text)
        # opencode may be opencode.cmd (npm): without `call` the exit line never runs.
        self.assertIn("@call opencode %*", text)
        ignored = lambda: (self.project / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertEqual(ignored().count("open-code.bat"), 1)
        self.assertIn("open-code.bat", self.init("--session", "x", scripts=build / "masterskills" / "scripts")["existing"])
        self.assertEqual(ignored().count("open-code.bat"), 1)


class PlanQueueTest(unittest.TestCase):
    def setUp(self):
        self.project = scratch_dir(self)
        self.inbox = self.project / "loc" / "inbox"
        (self.inbox / "done").mkdir(parents=True)
        (self.project / "loc" / "state").mkdir()

    def write(self, rel: str, text: str = "x\n") -> Path:
        path = self.project / rel
        path.write_text(text, encoding="utf-8")
        return path

    def queue(self, *args: str) -> dict:
        result = run("plan_queue.py", "--project", ".", *args, cwd=self.project)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        return json.loads(result.stdout)

    def test_lists_open_plans_in_group_order(self):
        for name in ("071-plan-2-hard-b.md", "070-plan-2-easy-a.md", "072-plan-1-medium-c.md",
                     "060-plan-old-topic.md", "073-brainstorm-x.md", "done/050-plan-1-easy-z.md"):
            self.write(f"loc/inbox/{name}")
        names = [Path(p["path"]).name for p in self.queue()["queue"]]
        self.assertEqual(names, ["060-plan-old-topic.md", "072-plan-1-medium-c.md",
                                 "070-plan-2-easy-a.md", "071-plan-2-hard-b.md"])

    def test_a_plan_waiting_for_planning_is_blocked_and_last(self):
        # A plan whose gate failed stays in loc/inbox/; orchestrating it first would stop the queue.
        self.write("loc/inbox/070-plan-1-easy-a.md", "**Status:** open — gate failed\n")
        self.write("loc/inbox/071-plan-2-hard-b.md", "**Status:** open\n")
        plans = self.queue()["queue"]
        self.assertEqual([(p["number"], p["blocked"]) for p in plans], [("071", None), ("070", "open — gate failed")])

    def test_make_room_shifts_groups_and_references(self):
        self.write("loc/inbox/070-plan-1-easy-a.md")
        self.write("loc/inbox/071-plan-2-hard-b.md", "**Source:** loc/inbox/done/069-brainstorm-x.md\n")
        self.write("loc/inbox/072-plan-1-medium-run.md")
        self.write("loc/inbox/075-plan-1-easy-urgent.md")
        self.write("loc/inbox/done/069-brainstorm-x.md", "→ plan loc/inbox/071-plan-2-hard-b.md (2026-10-18)\n")
        self.write("loc/inbox/074-deferred-y.md", "**Source:** loc/inbox/070-plan-1-easy-a.md\n")
        self.write("loc/state/072.json", json.dumps({"plan": "loc/inbox/072-plan-1-medium-run.md", "phase": "build"}))
        self.write("loc/state/070.json", json.dumps({"plan": "loc/inbox/070-plan-1-easy-a.md", "phase": "done"}))
        self.write("loc/MEMORY.md", "Details: loc/inbox/071-plan-2-hard-b.md\n")
        self.queue("--make-room", "1", "--keep", "075")
        names = sorted(p.name for p in self.inbox.glob("*-plan-*.md"))
        self.assertEqual(names, ["070-plan-2-easy-a.md", "071-plan-3-hard-b.md",
                                 "072-plan-1-medium-run.md", "075-plan-1-easy-urgent.md"])
        read = lambda rel: (self.project / rel).read_text(encoding="utf-8")
        self.assertIn("loc/inbox/071-plan-3-hard-b.md", read("loc/inbox/done/069-brainstorm-x.md"))
        self.assertIn("loc/inbox/070-plan-2-easy-a.md", read("loc/inbox/074-deferred-y.md"))
        self.assertIn("loc/inbox/070-plan-2-easy-a.md", read("loc/state/070.json"))
        self.assertIn("loc/inbox/071-plan-3-hard-b.md", read("loc/MEMORY.md"))
        self.assertIn("072-plan-1-medium-run.md", read("loc/state/072.json"))

    def test_set_assigns_groups(self):
        self.write("loc/inbox/070-plan-easy-a.md")
        self.write("loc/inbox/068-plan-1-medium-b.md")
        self.write("loc/inbox/060-plan-c.md")
        self.write("loc/inbox/061-plan-run.md")
        self.write("loc/state/061.json", json.dumps({"plan": "loc/inbox/061-plan-run.md", "phase": "build"}))
        self.write("loc/MEMORY.md", "Details: loc/inbox/070-plan-easy-a.md, loc/inbox/060-plan-c.md\n")
        out = self.queue("--set", "070=1", "--set", "068=2", "--set", "060=3", "--set", "061=4")
        names = sorted(p.name for p in self.inbox.glob("*-plan-*.md"))
        self.assertEqual(names, ["060-plan-3-c.md", "061-plan-run.md", "068-plan-2-medium-b.md",
                                 "070-plan-1-easy-a.md"])
        memory = (self.project / "loc/MEMORY.md").read_text(encoding="utf-8")
        self.assertIn("loc/inbox/070-plan-1-easy-a.md", memory)
        self.assertIn("loc/inbox/060-plan-3-c.md", memory)
        self.assertEqual(out["skipped"], ["061"])
        self.assertEqual([p["number"] for p in out["queue"]], ["061", "070", "068", "060"])
        self.assertEqual(out["queue"][3]["group"], 3)

    def test_skills_use_the_queue(self):
        planning = (ROOT / "skills" / "loc-planning" / "references" / "plan.md").read_text(encoding="utf-8")
        orchestrate = (ROOT / "skills" / "loc-orchestrate" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("plan_queue.py --set", planning)
        self.assertIn("plan_queue.py", orchestrate)


if __name__ == "__main__":
    unittest.main()
