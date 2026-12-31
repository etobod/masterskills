"""diagram_keep.py makes a diagram permanent: the files and its one topic line, all or nothing (B-19)."""

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scripts import ROOT, run, scratch_dir  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
import diagram_keep  # noqa: E402
import document_update  # noqa: E402

CLAUDE = "# Project\r\n\r\n```md\r\n## Diagrams\r\n```\r\n\r\n## Diagrams\r\n<!-- Topics, one per line.\r\n## Diagrams\r\n-->\r\n\r\n## Limits\r\n- None  \r\n"
LINE = "- saving an entry: `loc/diagrams/save-entry.md`"


class DiagramKeepTest(unittest.TestCase):
    def setUp(self):
        self.project = scratch_dir(self)
        self.kept = self.project / "loc" / "diagrams"
        (self.kept / "tmp").mkdir(parents=True)
        self.write("CLAUDE.md", CLAUDE)
        self.write("loc/PRD.md", "# PRD\r\n\n## Goal\nNotes.\r\n")
        self.write("loc/diagrams/tmp/save-entry.md", "# Saving an entry\n")
        self.write("loc/diagrams/tmp/other.md", "# Other\n")

    def write(self, name: str, text: str) -> None:
        (self.project / name).write_bytes(text.encode("utf-8"))

    def files(self) -> dict:
        return {path.relative_to(self.project).as_posix(): path.read_bytes()
                for path in sorted(self.project.rglob("*")) if path.is_file()}

    def keep(self, slug: str = "save-entry", topic: str = "saving an entry", code: int = 0) -> dict:
        out = run("diagram_keep.py", "--project", ".", "--slug", slug, "--topic", topic, cwd=self.project)
        self.assertEqual(out.returncode, code, out.stdout + out.stderr)
        return json.loads(out.stdout)

    def refused(self, reason: str, **given) -> None:
        before = self.files()
        result = self.keep(code=2, **given)
        self.assertFalse(result["ok"])
        self.assertIn(reason, result["error"])
        self.assertEqual(self.files(), before)

    def expected(self, before: dict, html: bool = False) -> dict:
        after = dict(before)
        for end in (".md", ".html") if html else (".md",):
            after[f"loc/diagrams/save-entry{end}"] = after.pop(f"loc/diagrams/tmp/save-entry{end}")
        after["CLAUDE.md"] = CLAUDE.replace("-->\r\n", f"-->\r\n{LINE}\r\n").encode("utf-8")
        return after

    def test_the_diagram_moves_and_its_topic_is_the_only_change(self):
        before = self.files()
        result = self.keep()
        self.assertEqual(self.files(), self.expected(before))
        self.assertEqual((result["ok"], result["changed"], result["files"]), (True, True, ["loc/diagrams/save-entry.md"]))

    def test_the_html_goes_with_it(self):
        self.write("loc/diagrams/tmp/save-entry.html", "<svg></svg>")
        before = self.files()
        self.keep()
        self.assertEqual(self.files(), self.expected(before, html=True))

    def test_keeping_twice_changes_nothing(self):
        self.keep()
        before = self.files()
        for topic in ("saving an entry", "how an entry is saved"):
            with self.subTest(topic=topic):
                self.assertFalse(self.keep(topic=topic)["changed"])
                self.assertEqual(self.files(), before)

    def test_a_topic_already_named_without_its_file_is_not_repeated(self):
        self.write("CLAUDE.md", CLAUDE.replace("-->\r\n", "-->\r\n- Saving an entry\r\n"))
        before = self.files()["CLAUDE.md"]
        self.keep()
        self.assertEqual(self.files()["CLAUDE.md"], before)

    def test_a_kept_diagram_gets_a_missing_topic(self):
        os.replace(self.kept / "tmp" / "save-entry.md", self.kept / "save-entry.md")
        self.assertTrue(self.keep()["changed"])
        self.assertEqual(self.files()["CLAUDE.md"].decode("utf-8").count(LINE), 1)

    def test_a_second_topic_goes_under_the_first(self):
        self.keep()
        self.keep(slug="other", topic="  the other\n thing ")
        self.assertIn(f"{LINE}\r\n- the other thing: `loc/diagrams/other.md`\r\n\r\n## Limits", self.files()["CLAUDE.md"].decode("utf-8"))

    def test_a_missing_section_is_added_once(self):
        self.write("CLAUDE.md", "# Project\n\n## Limits\n- None")
        self.keep()
        self.keep(slug="other", topic="other")
        self.assertEqual(self.files()["CLAUDE.md"].decode("utf-8"),
                         f"# Project\n\n## Limits\n- None\n\n## Diagrams\n{LINE}\n- other: `loc/diagrams/other.md`\n")

    def test_what_cannot_be_kept_is_refused_and_changes_nothing(self):
        self.refused("no diagram", slug="missing")
        for slug in ("../PRD", "a/b", "", "A b", "tmp/x"):
            with self.subTest(slug=slug):
                self.refused("slug", slug=slug)
        for topic in ("", "  ", "a <!-- b"):
            with self.subTest(topic=topic):
                self.refused("topic", topic=topic)
        self.write("loc/diagrams/save-entry.md", "# An older one\n")
        self.refused("already there")

    def test_a_conflict_of_the_html_alone_is_refused_whole(self):
        self.write("loc/diagrams/tmp/save-entry.html", "<svg>new</svg>")
        self.write("loc/diagrams/save-entry.html", "<svg>old</svg>")
        self.refused("already there")

    def test_no_claude_md_is_refused(self):
        (self.project / "CLAUDE.md").unlink()
        self.refused("CLAUDE.md")

    def test_a_failed_write_leaves_no_part_of_it(self):
        self.write("loc/diagrams/tmp/save-entry.html", "<svg></svg>")
        before, real = self.files(), os.replace
        for failing in ("save-entry.md", "save-entry.html", "CLAUDE.md"):
            def replace(source, target, failing=failing):
                if Path(target).name == failing and str(source).endswith(".new"):
                    raise OSError("disk full")
                real(source, target)
            with self.subTest(failing=failing), mock.patch.object(document_update.os, "replace", replace):
                result = diagram_keep.keep(self.project, "save-entry", "saving an entry")
                self.assertFalse(result["ok"])
                self.assertEqual(self.files(), before)

    def test_a_source_that_cannot_be_deleted_is_named_and_the_next_keep_removes_it(self):
        with mock.patch.object(Path, "unlink", side_effect=PermissionError("open")):
            result = diagram_keep.move(self.project, [self.kept / "tmp" / "other.md"])
        self.assertEqual(result, ["loc/diagrams/tmp/other.md"])
        self.write("loc/diagrams/save-entry.md", "# Saving an entry\n")
        self.keep()
        self.assertFalse((self.kept / "tmp" / "save-entry.md").exists())


if __name__ == "__main__":
    unittest.main()
