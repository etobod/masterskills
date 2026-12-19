"""The test suite's own shape: a file run directly runs all its tests, and no run caches bytecode."""
import re
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
MAIN = 'if __name__ == "__main__":\n    unittest.main()\n'


def files():
    return sorted(TESTS.glob("test_*.py"))


class SuiteShapeTest(unittest.TestCase):
    def test_a_main_block_ends_its_file(self):
        for path in files():
            text = path.read_text(encoding="utf-8")
            if "__main__" in text:
                with self.subTest(file=path.name):
                    self.assertTrue(text.endswith(MAIN), "a test class below the block is skipped by a direct run")

    def test_every_python_spawn_runs_with_dash_b(self):
        for path in files():
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if re.search(r"\[sys\.executable,", line):
                    with self.subTest(file=path.name, line=number):
                        self.assertIn('[sys.executable, "-B",', line)


if __name__ == "__main__":
    unittest.main()
