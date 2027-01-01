"""qa_temp.py removes only the directories a QA test made itself (035 B-14, PRD 3.6.5)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = ROOT / "tmp" / "scratch"


class QaTempTest(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.base = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, self.base, True)
        self.project = self.base / "project"
        self.tmp = self.project / "loc" / "tmp"
        self.tmp.mkdir(parents=True)

    def own(self, name: str, owner: str = "018 export", folder: Path = None) -> Path:
        made = (folder or self.tmp) / name
        made.mkdir(parents=True)
        (made / "out.csv").write_text("a;b\n", encoding="utf-8")
        if owner:
            (made / ".qa-owner").write_text(owner + "\n", encoding="utf-8")
        return made

    def clean(self, *tests, plan: str = "018") -> tuple:
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "qa_temp.py"), "clean", "--plan", plan,
                                 "--tests", *tests], cwd=self.project, capture_output=True, text=True, encoding="utf-8",
                                env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.project)})
        self.assertIn(result.returncode, (0, 1, 2), result.stderr)
        return result.returncode, json.loads(result.stdout) if result.stdout else {}

    def test_what_a_cut_test_left_is_saved_then_removed(self):
        left = self.own("qa-018-export-a1b2")
        (left / "deep").mkdir()
        (left / "deep" / "run.log").write_text("Traceback\n", encoding="utf-8")
        code, out = self.clean("export")
        self.assertEqual((code, out["clean"]), (0, False))  # its teardown does not work: the test is corrected
        self.assertFalse(left.exists())
        self.assertTrue(self.tmp.is_dir())
        saved = self.project / "loc" / "state" / "018" / "qa" / "qa-018-export-a1b2"
        self.assertEqual((saved / "deep" / "run.log").read_text(encoding="utf-8"), "Traceback\n")
        self.assertEqual(out["removed"][0]["dir"], "loc/tmp/qa-018-export-a1b2")
        self.assertEqual(out["removed"][0]["saved"], "loc/state/018/qa/qa-018-export-a1b2")

    def test_a_file_too_big_to_keep_is_named(self):
        left = self.own("qa-018-export-k2")
        (left / "video.webm").write_bytes(b"0" * 1_000_001)
        out = self.clean("export")[1]
        self.assertIn("video.webm", json.dumps(out["removed"]))
        self.assertEqual([p.name for p in (self.project / "loc/state/018/qa/qa-018-export-k2").iterdir()], ["out.csv"])

    def test_nothing_left_is_clean(self):
        self.assertEqual(self.clean("export"), (0, {"clean": True, "removed": [], "kept": []}))
        shutil.rmtree(self.tmp)
        self.assertTrue(self.clean("export")[1]["clean"])

    def test_a_directory_of_another_owner_stays(self):
        others = [self.own("qa-018-export-old1", owner=""),  # there before, or not made by the test
                  self.own("qa-018-export-old2", owner="018 import"),
                  self.own("qa-018-import-c3", owner="018 import"),
                  self.own("qa-018-export-csv-d4", owner="018 export-csv"),
                  self.own("qa-017-export-e5", owner="017 export"),
                  self.own("design", owner="018 export"),
                  self.own("qa-018-export-f6", folder=self.project)]
        code, out = self.clean("export")
        self.assertEqual((code, out["removed"]), (0, []))
        for path in others:
            self.assertTrue((path / "out.csv").is_file(), path)
        self.assertEqual({row["dir"] for row in out["kept"]}, {"loc/tmp/qa-018-export-old1", "loc/tmp/qa-018-export-old2"})

    def link(self, link: Path, target: Path) -> None:
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError:
            if os.name != "nt":
                raise
            subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)

    def test_a_link_out_of_the_folder_is_never_followed(self):
        outside = self.own("outside", folder=self.base)
        self.link(self.tmp / "qa-018-export-link", outside)
        inside = self.own("qa-018-export-g7")
        self.link(inside / "more", outside)
        out = self.clean("export")[1]
        self.assertTrue((outside / "out.csv").is_file())
        self.assertFalse(inside.exists())
        self.assertEqual([row["dir"] for row in out["kept"]], ["loc/tmp/qa-018-export-link"])
        self.assertFalse((self.project / "loc/state/018/qa/qa-018-export-g7/more").exists())

    def test_a_tmp_folder_outside_the_project_is_refused(self):
        outside = self.base / "elsewhere"
        self.own("qa-018-export-h8", folder=outside)
        self.tmp.rmdir()
        self.link(self.tmp, outside)
        code, out = self.clean("export")
        self.assertEqual(code, 1)
        self.assertIn("error", out)
        self.assertTrue((outside / "qa-018-export-h8" / "out.csv").is_file())

    def test_a_name_that_is_a_path_or_a_pattern_is_refused(self):
        kept = self.own("qa-018-export-i9")
        for tests, plan in ((["*"], "018"), (["../export"], "018"), (["export"], "*"), (["export"], "..")):
            self.assertNotEqual(self.clean(*tests, plan=plan)[0], 0)
        self.assertTrue(kept.is_dir())

    def test_what_cannot_be_saved_is_not_removed(self):
        left = self.own("qa-018-export-j1")
        (self.project / "loc" / "state").mkdir()
        (self.project / "loc" / "state" / "018").write_text("a file, not a directory", encoding="utf-8")
        code, out = self.clean("export")
        self.assertEqual(code, 1)
        self.assertIn("error", out)
        self.assertTrue((left / "out.csv").is_file())


if __name__ == "__main__":
    unittest.main()
