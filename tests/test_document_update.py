"""document_update.py: an approved set of document changes is written whole or not at all, and never loses a wording."""

import io
import json
import os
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

import document_update  # noqa: E402

PRD, CLAUDE = "# PRD\r\n\r\n## Goal\r\nGreet.\r\n", "# app\n\n## Commands\n- Run: `node app.js`\n\n## Limits\n- no network\n"
SET = "loc/tmp/frame-set.json"


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class DocumentationTest(unittest.TestCase):
    """What a reader of the repository is told about AC-05 and AC-06."""

    def bullet(self, name: str) -> str:
        return read("README.md").split(f"**{name}**", 1)[1].split("\n", 1)[0]

    def test_the_readme_tells_who_checks_a_question_first(self):
        text = self.bullet("Only you decide what needs your answer.")
        for part in ("`architect`", "`judge`", "three rounds", "no longer true", "both sources", "waits"):
            self.assertIn(part, text)

    def test_the_readme_tells_what_a_failed_write_leaves(self):
        text = self.bullet("Your guidelines change only on your word.")
        for part in ("`document_update.py`", "all or none", "original", "how to recover", "first test command", "`loc-debug`"):
            self.assertIn(part, text)
        self.assertNotIn("written in one step", text)


class DocumentUpdateTest(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.project = Path(tempfile.mkdtemp(dir=SCRATCH)).resolve()
        self.addCleanup(shutil.rmtree, self.project, True)
        (self.project / "loc" / "tmp").mkdir(parents=True)
        self.write("loc/PRD.md", PRD)
        self.write("CLAUDE.md", CLAUDE)

    def write(self, name: str, text: str) -> None:
        (self.project / name).write_bytes(text.encode("utf-8"))

    def text(self, name: str) -> str:
        return (self.project / name).read_bytes().decode("utf-8")

    def names(self, pattern: str) -> list:
        return sorted(p.name for p in self.project.rglob(pattern))

    def run_script(self, *args) -> dict:
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "document_update.py"), args[0],
                                 "--project", str(self.project), *args[1:]], capture_output=True, text=True, encoding="utf-8")
        self.assertTrue(result.stdout.strip(), result.stderr[-600:])
        data = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0 if data["ok"] else 1)
        return data

    def prepared(self, prd: str = PRD, claude: str = CLAUDE) -> dict:
        data = self.run_script("prepare", "--manifest", SET, "loc/PRD.md", "CLAUDE.md")
        self.assertTrue(data["ok"], data)
        for pair, text in zip(data["documents"], (prd, claude)):
            self.write(pair["after"], text)
        return data

    def apply(self) -> dict:
        """In this process, so that a write can be made to fail."""
        with mock.patch.object(sys, "argv", ["document_update.py", "apply", "--project", str(self.project), "--manifest", SET]), \
                mock.patch.object(sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="utf-8")) as out:
            document_update.main()
            out.seek(0)
            return json.loads(out.read())

    def test_the_whole_set_is_written_and_the_copies_go(self):
        data = self.prepared(PRD + "\r\n## Core idea\r\nFast.\r\n", CLAUDE + "- no telemetry\n")
        self.assertEqual((self.text("loc/PRD.md"), self.text("CLAUDE.md")), (PRD, CLAUDE))
        result = self.run_script("apply", "--manifest", SET)
        self.assertEqual(result["written"], ["loc/PRD.md", "CLAUDE.md"])
        self.assertIn("\r\n## Core idea", self.text("loc/PRD.md"))
        self.assertIn("no telemetry", self.text("CLAUDE.md"))
        self.assertEqual([p for pair in data["documents"] for p in (pair["before"], pair["after"])
                          if (self.project / p).exists()], [])
        self.assertEqual(self.names("*.new") + self.names("*.old"), [])

    def test_a_document_without_a_change_is_not_touched(self):
        self.prepared(claude=CLAUDE + "- no telemetry\n")
        path = self.project / "loc" / "PRD.md"
        os.utime(path, ns=(1_000_000_000, 1_000_000_000))
        self.assertEqual(self.run_script("apply", "--manifest", SET)["written"], ["CLAUDE.md"])
        self.assertEqual((path.stat().st_mtime_ns, self.text("loc/PRD.md")), (1_000_000_000, PRD))

    def test_prepare_again_keeps_the_drafts(self):
        self.prepared(prd=PRD + "Fast.\r\n")
        again = self.run_script("prepare", "--manifest", SET, "loc/PRD.md", "CLAUDE.md")
        self.assertTrue(again["continued"])
        self.assertIn("Fast.", self.text(again["documents"][0]["after"]))

    def test_everything_is_checked_before_the_first_write(self):
        locked = CLAUDE + "\n## Mine\nREAD-ONLY FOR AI\n- mine\n"
        for name, spoil, phrase in (
                ("changed meanwhile", lambda pairs: self.write("CLAUDE.md", CLAUDE + "- theirs\n"), "changed meanwhile"),
                ("draft gone", lambda pairs: (self.project / pairs[1]["after"]).unlink(), "no such file"),
                ("the user's section", lambda pairs: [self.write("CLAUDE.md", locked), self.write(pairs[1]["before"], locked)],
                 "READ-ONLY FOR AI"),
                ("a set without drafts", lambda pairs: self.write(SET, json.dumps({"documents": [{"path": "loc/PRD.md"}]})),
                 "expected documents with path, before and after"),
                ("outside", lambda pairs: self.write(SET, json.dumps({"documents": [{**pairs[1], "path": "../x.md"}]})), "outside")):
            with self.subTest(name=name):
                self.setUp()
                pairs = self.prepared(PRD + "Fast.\r\n", CLAUDE + "- no telemetry\n")["documents"]
                spoil(pairs)
                claude = self.text("CLAUDE.md")
                result = self.run_script("apply", "--manifest", SET)
                self.assertFalse(result["ok"])
                self.assertIn(phrase, " ".join(result["problems"]))
                self.assertEqual((self.text("loc/PRD.md"), self.text("CLAUDE.md")), (PRD, claude))
                self.assertTrue((self.project / pairs[0]["after"]).is_file())

    def fail(self, broken, restore_too: bool):
        real, write, seen = os.replace, Path.write_bytes, []

        def replace(source, target):
            if Path(target).name == broken or (restore_too and seen and not str(target).endswith((".new", ".old"))):
                seen.append(target)
                raise PermissionError("in use")
            real(source, target)

        def write_bytes(path, data):
            if restore_too and seen and path.suffix == ".md":
                raise PermissionError("in use")
            return write(path, data)

        return mock.patch.object(os, "replace", replace), mock.patch.object(Path, "write_bytes", write_bytes)

    def test_a_failed_write_puts_the_others_back(self):
        pairs = self.prepared(PRD + "Fast.\r\n", CLAUDE + "- no telemetry\n")["documents"]
        one, two = self.fail("CLAUDE.md", False)
        with one, two:
            result = self.apply()
        self.assertFalse(result["ok"])
        self.assertEqual((result["changed"], result["restored"]), ([], ["loc/PRD.md"]))
        self.assertEqual((self.text("loc/PRD.md"), self.text("CLAUDE.md")), (PRD, CLAUDE))
        self.assertEqual(self.names("*.new"), ["CLAUDE.md.new", "PRD.md.new"])
        self.assertIn("Fast.", self.text("loc/PRD.md.new"))
        self.assertTrue((self.project / pairs[1]["after"]).is_file())
        self.assertIn("run the same command again", result["recover"])
        self.assertTrue(self.run_script("apply", "--manifest", SET)["ok"])

    def test_a_failed_restoration_never_reads_as_untouched_or_applied(self):
        self.prepared(PRD + "Fast.\r\n", CLAUDE + "- no telemetry\n")
        one, two = self.fail("CLAUDE.md", True)
        with one, two:
            result = self.apply()
        self.assertFalse(result["ok"])
        self.assertEqual((result["changed"], result["restored"]), (["loc/PRD.md"], []))
        self.assertNotIn("nothing was written", json.dumps(result))
        self.assertEqual(self.text("loc/PRD.md.old"), PRD)
        self.assertIn("loc/PRD.md.old", result["kept"])
        self.assertIn("document_update.py restore loc/PRD.md", result["recover"])
        self.assertIn("restore", " ".join(self.run_script("apply", "--manifest", SET)["problems"]))
        self.assertTrue(self.run_script("restore", "loc/PRD.md")["ok"])
        self.assertEqual(self.text("loc/PRD.md"), PRD)
        self.assertTrue(self.run_script("apply", "--manifest", SET)["ok"])

    def test_an_original_that_cannot_be_cleared_never_blocks_a_later_set(self):
        self.prepared(PRD + "Fast.\r\n", CLAUDE + "- no telemetry\n")
        real = Path.unlink

        def unlink(path, missing_ok=False):
            if path.name == "CLAUDE.md.old":
                raise PermissionError("in use")
            real(path, missing_ok=missing_ok)

        with mock.patch.object(Path, "unlink", unlink):
            result = self.apply()
        self.assertFalse(result["ok"])
        self.assertEqual((result["changed"], self.text("loc/PRD.md"), self.text("CLAUDE.md")), ([], PRD, CLAUDE))
        self.write("CLAUDE.md.old", CLAUDE)  # what a failed clearing leaves: the text the document has
        self.assertTrue(self.run_script("apply", "--manifest", SET)["ok"])
        self.assertEqual(self.names("*.old"), [])

    def test_a_new_document_that_cannot_stay_is_removed(self):
        (self.project / "loc" / "PRD.md").unlink()
        self.prepared(PRD, CLAUDE + "- no telemetry\n")
        one, two = self.fail("CLAUDE.md", False)
        with one, two:
            self.assertFalse(self.apply()["ok"])
        self.assertFalse((self.project / "loc" / "PRD.md").exists())

    # ---- the first test command (PRD 1.2.6, 4.4.12)

    def test_the_first_command_is_added_and_nothing_else(self):
        data = self.run_script("first-command", "--command", "node --test tests/")
        self.assertTrue(data["ok"], data)
        self.assertEqual(self.text("CLAUDE.md"),
                         CLAUDE.replace("- Run: `node app.js`\n", "- Run: `node app.js`\n- Tests: `node --test tests/`\n"))

    def test_an_existing_command_is_never_changed(self):
        self.write("CLAUDE.md", CLAUDE.replace("- Run:", "- Tests: `npm test`\n- Run:"))
        before = self.text("CLAUDE.md")
        data = self.run_script("first-command", "--command", "node --test tests/")
        self.assertIn("already", " ".join(data["problems"]))
        self.assertEqual(self.text("CLAUDE.md"), before)

    def test_only_a_one_line_test_command_fits_the_exception(self):
        for command in ("", "node app.js", "node --test\n- x"):
            with self.subTest(command=command):
                self.assertFalse(self.run_script("first-command", "--command", command)["ok"])
                self.assertEqual(self.text("CLAUDE.md"), CLAUDE)

    def test_the_users_own_commands_section_stays_as_it_is(self):
        locked = CLAUDE.replace("## Commands\n", "## Commands\nREAD-ONLY FOR AI\n")
        self.assertNotEqual(locked, CLAUDE)
        self.write("CLAUDE.md", locked)
        data = self.run_script("first-command", "--command", "node --test tests/")
        self.assertIn("READ-ONLY FOR AI", " ".join(data["problems"]))
        self.assertEqual(self.text("CLAUDE.md"), locked)

    # ---- who uses it

    def test_the_frame_is_written_as_one_set(self):
        draft = read("skills/loc-init/references/draft.md").split("## Once accepted", 1)[1]
        order = [draft.index(part) for part in ("document_update.py prepare", "document_update.py apply", "migrate.py")]
        self.assertEqual(order, sorted(order))
        self.assertNotIn("last and in one write", draft)
        self.assertIn("document_update.py", read("agents/framer.md"))


if __name__ == "__main__":
    unittest.main()
