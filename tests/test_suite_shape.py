"""The test suite's own shape: a file run directly runs all its tests, no run caches bytecode, and the parts map names every file."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))
from test_scripts import scratch_dir  # noqa: E402
ROOT = TESTS.parent
TEST_PLAN = ROOT / "loc" / "TEST-PLAN.md"  # not in git
MAIN = 'if __name__ == "__main__":\n    unittest.main()\n'


def files():
    return sorted(TESTS.glob("test_*.py"))


class SuiteShapeTest(unittest.TestCase):
    def test_a_main_block_ends_its_file(self):
        for path in files():
            with self.subTest(file=path.name):
                self.assertTrue(path.read_text(encoding="utf-8").endswith("\n\n\n" + MAIN),
                                "without the block a direct run tests nothing; a test class below it is skipped")

    @unittest.skipUnless(TEST_PLAN.is_file(), "no loc/TEST-PLAN.md: loc/ is not in git, so a fresh clone has no parts map")
    def test_the_parts_map_of_this_repository_is_complete(self):  # 035 B-25
        out = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "parts_map.py"), "--project", str(ROOT), "--check"],
                             capture_output=True, text=True, encoding="utf-8")
        data = json.loads(out.stdout)
        self.assertEqual({key: data.get(key) for key in ("new", "stale", "duplicates", "owners", "unmapped")},
                         dict.fromkeys(("new", "stale", "duplicates", "owners", "unmapped"), []))
        self.assertEqual((out.returncode, data["ok"]), (0, True))
        owners = sorted(file for row in data["rows"] for file in row["files"])
        self.assertEqual(owners, [f"tests/{path.name}" for path in files()])

    def test_every_python_spawn_runs_with_dash_b(self):
        for path in files():
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if re.search(r"\[sys\.executable,", line):
                    with self.subTest(file=path.name, line=number):
                        self.assertIn('[sys.executable, "-B",', line)


class ShellDependencyTest(unittest.TestCase):
    """035 B-25: a test that needs `sh` or `bash` says so when there is none, and a shell that is there hides no failure."""

    PY_SH = "tests.test_hooks.PyShTest"
    CHECK = ("tests.test_scenario_runner.ScenarioShellIntegrationTest"
             ".test_a_check_passes_only_when_its_command_succeeds_and_says_so")

    def suite(self, name: str, path: str, **env: str) -> str:
        """What the verbose run of these tests prints, with this PATH."""
        kept = {key: value for key, value in os.environ.items() if key.upper() not in ("PATH", "SCENARIO_BASH")}
        out = subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", name], cwd=ROOT, capture_output=True, text=True,
                             encoding="utf-8", errors="replace", env={**kept, "PATH": path, **env})
        return out.stderr

    def without(self, *commands: str) -> str:
        """The PATH without the directories that hold these commands."""
        return os.pathsep.join(folder for folder in os.environ.get("PATH", "").split(os.pathsep)
                               if folder and not any(shutil.which(command, path=folder) for command in commands))

    def test_without_the_shell_its_tests_are_skipped_by_name(self):
        for name, command in ((self.PY_SH, "sh"), (self.CHECK, "bash")):
            with self.subTest(command):
                said = self.suite(name, self.without("sh", "bash"))
                self.assertRegex(said, f"skipped ['\"]`{command}` is not on PATH")
                self.assertRegex(said, r"(?m)^OK \(skipped=[1-9]")

    @unittest.skipUnless(shutil.which("sh") and shutil.which("bash"), "`sh` or `bash` is not on PATH")
    def test_with_the_shell_every_one_of_them_runs(self):
        bash = shutil.which("bash")
        for name, path, env in ((self.PY_SH, os.environ["PATH"], {}), (self.CHECK, os.environ["PATH"], {}),
                                (self.CHECK, self.without("sh", "bash"), {"SCENARIO_BASH": bash})):
            with self.subTest(name=name, **env):
                said = self.suite(name, path, **env)
                self.assertRegex(said, r"(?m)^Ran [1-9]")
                self.assertRegex(said, r"(?m)^OK$", said)

    @unittest.skipUnless(shutil.which("sh") and shutil.which("bash"), "`sh` or `bash` is not on PATH")
    def test_a_shell_that_fails_is_a_failure_not_a_skip(self):
        # An executable that is no shell: Python itself, which cannot run what it is given.
        for command, name, env in (("sh", self.PY_SH, {}), ("bash", self.CHECK, {"SCENARIO_BASH": sys.executable}),
                                   ("bash", self.CHECK, {"SCENARIO_BASH": str(ROOT / "no-such-bash")})):
            with self.subTest(command, **env):
                folder = scratch_dir(self)
                if not env:
                    shell = folder / ("sh.cmd" if os.name == "nt" else "sh")
                    shell.write_text("@exit /b 9\n" if os.name == "nt" else "#!/no/such/shell\n", encoding="utf-8")
                    shell.chmod(0o755)
                said = self.suite(name, str(folder) + os.pathsep + self.without("sh", "bash"), **env)
                self.assertRegex(said, r"(?m)^FAILED \((failures|errors)=", said)
                self.assertNotIn("skipped", said)


if __name__ == "__main__":
    unittest.main()
