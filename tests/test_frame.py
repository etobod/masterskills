"""Tests for scripts/frame.py: no goal, no work."""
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
TEMPLATE = (ROOT / "templates" / "loc" / "PRD.md").read_text(encoding="utf-8")
FULL = ("# PRD\n\n## Goal\nA guide that tells a player which items to keep.\n\n"
        "## Core idea\n- **Data first.** Prices come from the trade site, never typed in.\n\n"
        "## Scenarios\n1. A player pastes an item and sees its worth within a second.\n")
WEIGHED = ("\n## Invariants\n- A price is never shown without its source.\n\n## Limits\n- none\n\n"
           "## User language\nPolish\n")
sys.path.insert(0, str(ROOT / "scripts"))
from migrate import FORMAT  # noqa: E402

COMMANDS = "# CLAUDE.md\n\n## Commands\n- Tests: `python -m unittest`\n- Fast tests: none yet\n" + WEIGHED


class FrameTest(unittest.TestCase):
    def run_frame(self, prd: str = None, claude: str = COMMANDS, version: str = f"{FORMAT}\n", plan: str = None) -> tuple:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, project, True)
        if prd is not None:
            (project / "loc").mkdir()
            (project / "loc" / "PRD.md").write_text(prd, encoding="utf-8")
            if version is not None:
                (project / "loc" / "VERSION").write_text(version, encoding="utf-8")
        if claude is not None:
            (project / "CLAUDE.md").write_text(claude, encoding="utf-8")
        if plan is not None:
            (project / "loc" / "inbox").mkdir()
            (project / "loc" / "inbox" / "012-plan-1-easy-x.md").write_text(plan, encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "frame.py"), "--project", str(project)],
                                capture_output=True, text=True, encoding="utf-8", env=env)
        return result.returncode, json.loads(result.stdout)

    def test_full_frame_passes(self):
        self.assertEqual(self.run_frame(FULL), (0, {"ok": True, "missing": []}))

    def test_empty_template_misses_all_three(self):
        code, out = self.run_frame(TEMPLATE.replace("{PROJECT}", "poe"))
        self.assertEqual(code, 1)
        self.assertEqual(out["missing"], ["loc/PRD.md ## Goal", "loc/PRD.md ## Core idea", "loc/PRD.md ## Scenarios"])

    def test_decisions_alone_are_no_frame(self):
        # The analysed project: an empty template with a filled Decisions list.
        prd = TEMPLATE.replace("{PROJECT}", "poe") + "\n- D-01: prices in chaos orbs. Reason: x. (2026-11-01)\n"
        code, out = self.run_frame(prd)
        self.assertEqual(code, 1)
        self.assertIn("loc/PRD.md ## Goal", out["missing"])

    def test_missing_heading_and_missing_file(self):
        code, out = self.run_frame(FULL.split("## Scenarios")[0])
        self.assertEqual(out["missing"], ["loc/PRD.md ## Scenarios"])
        code, out = self.run_frame(None)
        self.assertEqual(code, 1)
        self.assertEqual(len([m for m in out["missing"] if m.startswith("loc/PRD.md")]), 3)

    def test_test_command_is_part_of_the_frame(self):
        for claude in ("# CLAUDE.md\n\n## Commands\n- Run: `npm start`\n" + WEIGHED,
                       "# CLAUDE.md\n\n## Commands\n<!-- Tests: `npm test` -->\n" + WEIGHED):
            with self.subTest(claude=claude):
                code, out = self.run_frame(FULL, claude)
                self.assertEqual((code, out["missing"]), (1, ["CLAUDE.md ## Commands: test command"]))

    def test_weighed_claude_sections_are_part_of_the_frame(self):
        # The repository's own developer CLAUDE.md: commands, no section a judge weighs by.
        code, out = self.run_frame(FULL, "# CLAUDE.md\n\n## Commands\n- Tests: `python -m unittest`\n- Fast tests: none yet\n")
        self.assertEqual((code, out["missing"]),
                         (1, ["CLAUDE.md ## Invariants", "CLAUDE.md ## Limits", "CLAUDE.md ## User language"]))
        template = (ROOT / "templates" / "CLAUDE.md").read_text(encoding="utf-8")
        code, out = self.run_frame(FULL, template + "\n- Tests: `npm test`\n")
        self.assertIn("CLAUDE.md ## Invariants", out["missing"])
        code, out = self.run_frame(FULL, None)
        self.assertEqual(out["missing"][-3:], ["CLAUDE.md ## Invariants", "CLAUDE.md ## Limits",
                                               "CLAUDE.md ## User language"])

    def test_explicit_none_fills_a_section(self):
        claude = COMMANDS.replace("- A price is never shown without its source.", "- none")
        self.assertEqual(self.run_frame(FULL, claude), (0, {"ok": True, "missing": []}))

    def test_old_loc_format_is_part_of_the_frame(self):
        for version, gap in (("1\n", [f"loc/ format 1: migrate to format {FORMAT}"]), (f"{FORMAT}\n", [])):
            with self.subTest(version=version):
                code, out = self.run_frame(FULL, version=version)
                self.assertEqual(out["missing"], gap)
        # No VERSION file is the oldest format.
        code, out = self.run_frame(FULL, version=None)
        self.assertEqual(out["missing"], [f"loc/ format 1: migrate to format {FORMAT}"])

    def test_plans_to_rework_are_listed(self):  # 022 AC-41
        for status, listed in (("needs rework (format 6)", ["012"]), ("ready", None)):
            with self.subTest(status):
                out = self.run_frame(FULL, plan=f"# Plan\n\n**Status:** {status}\n")[1]
                self.assertEqual(out.get("rework"), listed)


if __name__ == "__main__":
    unittest.main()
