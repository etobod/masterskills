"""Tests for scripts/check_plan.py: acceptance criteria, and milestones that hold no check."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Scratch files stay inside the repository (nothing is written outside it), in an ignored directory.
SCRATCH = ROOT / "tmp" / "scratch" / "tests"

HEAD = """# 007 — Plan: powitania

**Type:** plan
**Status:** open

## Goal
Powitanie w wybranym języku.

## Acceptance criteria
- AC-01: `greet("Ann", "pl")` zwraca `"Cześć, Ann"`

## Out of scope
Tłumaczeń spoza listy.

## Not defended against
- none

## Code context
- `app.py:1`

## Milestones

"""
TAIL = """
## Risks and decisions
Brak.
"""

SUITE = """### M1 — test suite
`loc/TEST-PLAN.md` skopiowany z `{path}`.
"""

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from migrate import FORMAT  # noqa: E402

COMMANDS = """# app

## Commands
<!-- Exact build, test, lint and run commands. Skills use these and never guess. -->
{command}

## Invariants
- two chains

## Limits
- none

## User language
English
"""

def plan(milestones: str) -> str:
    return HEAD + milestones + TAIL


FRAME_PRD = ("# PRD\n\n## Goal\nGreet visitors in their language.\n\n## Core idea\n- One greeting per visit.\n\n"
             "## Scenarios\n1. A visitor opens the page and is greeted.\n")


class CheckPlanTest(unittest.TestCase):
    def run_check(self, text: str, suite: bool = True, ready: bool = False, files: tuple = (),
                  claude: str = None, name: str = "007-plan-1-easy-powitania.md", prd: str = FRAME_PRD,
                  contents: dict = None) -> tuple:
        """Check `text` as a plan of a project that has a test suite (`loc/TEST-PLAN.md` and a test
        command in `CLAUDE.md`) or not; `files` are created in the project first, `claude` is its
        `CLAUDE.md`, `ready` adds `--ready`."""
        SCRATCH.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, directory, True)
        if suite:
            (directory / "loc").mkdir()
            (directory / "loc" / "TEST-PLAN.md").write_text("# TEST-PLAN\n", encoding="utf-8")
            (directory / "loc" / "VERSION").write_text(f"{FORMAT}\n", encoding="utf-8")
            (directory / "CLAUDE.md").write_text(COMMANDS.format(command="`python -m unittest`\n- Fast tests: none yet"),
                                                 encoding="utf-8")
            (directory / "loc" / "PRD.md").write_text(prd, encoding="utf-8")
        for rel in files:
            (directory / rel).parent.mkdir(parents=True, exist_ok=True)
            (directory / rel).write_text("# 001\n", encoding="utf-8")
        for rel, body in (contents or {}).items():
            (directory / rel).parent.mkdir(parents=True, exist_ok=True)
            (directory / rel).write_text(body, encoding="utf-8")
        if claude is not None:
            (directory / "CLAUDE.md").write_text(claude, encoding="utf-8")
        path = directory / name
        path.write_text(text, encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        command = [sys.executable, "-B", str(ROOT / "scripts" / "check_plan.py"), str(path)] + (["--ready"] if ready else [])
        result = subprocess.run(command,
                                capture_output=True, text=True, encoding="utf-8", cwd=directory, env=env)
        return result.returncode, json.loads(result.stdout)

    def problems(self, out: dict) -> str:
        return "\n".join(issue["problem"] for issue in out["issues"])

    def defended(self, section: str) -> str:
        text = plan("### M1 — opis\n")
        return text.replace("## Not defended against\n- none\n", section)

    def test_the_users_section_is_not_checked(self):
        # 024 B-21, AC-15: the human's scratchpad passes whatever it says; no milestone comes from it.
        text = plan("### M1 — opis\n").replace("## Goal\n", "## User's section\n- TODO <ask Ann>: add dark mode\n\n## Goal\n", 1)
        code, out = self.run_check(text)
        self.assertEqual((code, out["issues"]), (0, []))
        self.assertEqual(out["milestones"], 1)
        template = (ROOT / "templates" / "loc" / "inbox" / "plan.md").read_text(encoding="utf-8")
        self.assertLess(template.index("## User's section"), template.index("## Goal"))

    def test_a_milestone_holds_no_check(self):
        # Issue #61: one check, at the plan's end; a milestone holds no proof, test run or performer.
        for line, what in (("**Proof:** `python app.py` → `OK`", "**Proof:**"),
                           ("**Performer:** auto", "**Performer:**"),
                           ("**No tests:** documents only", "**No tests:**")):
            with self.subTest(line=line):
                text = plan(f"### M1 — powitanie\nFunkcja `greet`.\n{line}\n")
                code, out = self.run_check(text)
                self.assertEqual(code, 1)
                self.assertIn(f"M1: a milestone holds no check ({what})", self.problems(out))
                code, out = self.run_check(text, ready=True)
                self.assertNotIn("holds no check", self.problems(out), "an older plan still runs")

    def test_a_manual_check_needs_no_performer(self):
        code, out = self.run_check(plan("### M1 — epicykle\nAnimacja.\n"
                                        "**Manual check:** open `index.html`, click Start; the epicycles draw smoothly\n"))
        self.assertEqual(code, 0, out)

    def test_none_defended_against_passes(self):
        code, out = self.run_check(self.defended("## Not defended against\n- none\n"))
        self.assertEqual(code, 0, out)

    def test_missing_defence_section_fails(self):
        code, out = self.run_check(self.defended(""))
        self.assertEqual(code, 1)
        self.assertIn("missing section: ## Not defended against", self.problems(out))

    def test_empty_defence_section_fails(self):
        code, out = self.run_check(self.defended("## Not defended against\nNic.\n"))
        self.assertEqual(code, 1)
        self.assertIn("empty section: ## Not defended against", self.problems(out))

    def test_unfilled_defence_placeholder_fails(self):
        code, out = self.run_check(self.defended(
            "## Not defended against\n- <who or what produces input the code does not defend against>\n"))
        self.assertEqual(code, 1)
        self.assertIn("unfilled placeholder", self.problems(out))

    def test_vague_english_phrase_fails(self):
        for phrase in ("to be confirmed", "we will see", "if it turns out", "maybe", "perhaps", "probably"):
            code, out = self.run_check(plan(f"### M1 — opis\n{phrase} later\n"))
            self.assertEqual(code, 1, phrase)
            self.assertIn(phrase, self.problems(out).lower())

    def test_moved_prd_fragment_is_history(self):
        text = plan("### M1 — opis\n").replace(
            "## Risks and decisions", "## PRD fragment\nPrzeniesione z loc/PRD.md 2026-10-15.\n"
            "### Eksport\nFormat do ustalenia, TODO.\n\n## Risks and decisions")
        code, out = self.run_check(text)
        self.assertEqual(code, 0, out)

    def test_criteria_in_a_milestone_are_an_older_format(self):
        # loc/ format 6: no test is written before the code, QA tests the acceptance criteria at the end (B-23).
        code, out = self.run_check(plan(
            "### M1 — powitanie po polsku\n"
            "**Criteria:**\n"
            "- K1: `greet(\"Ann\", \"pl\")` zwraca `\"Cześć, Ann\"` → `test_app.py::test_polish`\n"
            ""))
        self.assertEqual(code, 1)
        self.assertIn("M1: loc/ format 6 has no **Criteria:** in a milestone", self.problems(out))

    def test_a_code_milestone_needs_no_tests_of_its_own(self):
        code, out = self.run_check(plan("### M1 — powitanie\nFunkcja `greet`.\n"
                                        ""), suite=False)
        self.assertEqual(code, 0, out)

    def test_acceptance_criteria_are_required_and_well_formed(self):
        body = plan("### M1 — opis\n")
        section = "## Acceptance criteria\n- AC-01: `greet(\"Ann\", \"pl\")` zwraca `\"Cześć, Ann\"`\n\n"
        code, out = self.run_check(body.replace(section, ""))
        self.assertEqual(code, 1)
        self.assertIn("missing section: ## Acceptance criteria", self.problems(out))
        for lines, problem in (("", "lists no criterion"),
                               ("- K1: greet works\n", "each line reads '- AC-NN"),
                               ("- AC-01: one\n- AC-01: two\n", "AC-01 twice")):
            with self.subTest(lines=lines):
                code, out = self.run_check(body.replace(section, f"## Acceptance criteria\n{lines}\n"))
                self.assertEqual(code, 1)
                self.assertIn(problem, self.problems(out))
        ok = "## Acceptance criteria\n- AC-01 (B-02): one\n<!-- note -->\n- AC-02 (added in run): two\n\n"
        code, out = self.run_check(body.replace(section, ok))
        self.assertEqual(code, 0, out)

    def ready_plan(self, record: str) -> str:
        return (plan("### M1 — opis\n")
                .replace("**Status:** open", "**Status:** open\n**Source:** loc/inbox/done/001-brainstorm-fourier.md")
                + "\n## Plan gate\n" + record + "\n## Resolution\n")

    SEARCH = ("### M1 — najlepsze polecenie\n"
              "**Kind:** search\n"
              "**Metric:** `python -B score.py` prints the pass rate\n"
              "**Quick metric:** same as Metric, 40 cases take seconds\n"
              "**Baseline:** 64, plan 006 ran the same metric on this code\n"
              "**Target:** >= 80\n"
              "**Budget:** {budget}\n"
              "**Give up:** no gain in 8 tries in a row\n"
              "**May change:** `prompt.txt`\n"
              "**Measure:** one run, the cases are deterministic\n"
              "**Hold-out:** none, 40 cases only\n"
              "**Proof:** {proof}\n")
    LOG_PROOF = ('`sh "${{CLAUDE_PLUGIN_ROOT}}/scripts/py.sh" scripts/search_log.py --check '
                 '--log loc/state/007/search-M1.md` → `ok`')

    def search(self, budget="50", proof=None) -> str:
        return plan(self.SEARCH.format(budget=budget, proof=proof or self.LOG_PROOF.format()))

    def test_search_milestone_needs_no_criteria(self):
        code, out = self.run_check(self.search())
        self.assertEqual(code, 0, out)

    def test_search_milestone_needs_its_fields(self):
        text = (self.search().replace("**Hold-out:** none, 40 cases only\n", "")
                .replace("**Target:** >= 80", "**Target:** 80%")
                .replace("**Quick metric:** same as Metric, 40 cases take seconds\n", ""))
        code, out = self.run_check(text)
        self.assertEqual(code, 1)
        self.assertIn("**Hold-out:**", self.problems(out))
        self.assertIn("**Quick metric:**", self.problems(out))
        self.assertIn("`>= <number>`", self.problems(out))

    def test_search_budget_over_50_needs_the_user(self):
        code, out = self.run_check(self.search(budget="80"))
        self.assertEqual(code, 1)
        self.assertIn("user's consent", self.problems(out))
        code, out = self.run_check(self.search(budget="80 — user approved 2026-11-03"))
        self.assertEqual(code, 0, out)
        code, out = self.run_check(self.search(budget="20"))
        self.assertEqual(code, 0, out)

    def test_search_proof_checks_the_log(self):
        code, out = self.run_check(self.search(proof="`python -B score.py` → `80`"))
        self.assertEqual(code, 1)
        self.assertIn("search_log.py --check", self.problems(out))

    def test_search_milestone_needs_its_log_proof(self):
        # 2.34.0 review: with no plan-wide proof count, only check_search catches a missing log proof.
        text = self.search().replace("**Proof:** " + self.LOG_PROOF.format() + "\n", "")
        self.assertNotIn("**Proof:**", text)
        code, out = self.run_check(text)
        self.assertEqual(code, 1)
        self.assertIn("M1: a search milestone needs its one **Proof:**", self.problems(out))

    def test_unknown_kind_fails(self):
        code, out = self.run_check(plan("### M1 — x\n**Kind:** tuning\n"
                                        ""))
        self.assertEqual(code, 1)
        self.assertIn("build or search", self.problems(out))

    def test_a_divergent_milestone_is_rejected(self):
        # Brainstorm 014: the recommended variant was built before the user picked; the pick now comes before the plan.
        text = plan("### M1 — app name and tagline\n**Kind:** divergent\n**Default:** a made-up word\n"
                    "**Variants:** 3\n**Proof:** `sh \"${CLAUDE_PLUGIN_ROOT}/scripts/py.sh\" scripts/divergent_log.py "
                    "--check --log loc/state/007/divergent-M1.md` → `ok`\n")
        code, out = self.run_check(text)
        self.assertEqual(code, 1)
        self.assertIn("a divergent choice is made by loc-planning before the plan", self.problems(out))
        self.assertIn("skills/loc-planning/references/divergent.md", self.problems(out))

    def test_a_whole_older_plan_still_passes_ready(self):
        # Brainstorm 024 B-05: a plan written before format 7 keeps every old line and still runs.
        old = ("### M1 — powitanie\n**Kind:** proof\nFunkcja `greet`.\n"
               "**Criteria:**\n- K1: `greet(\"Ann\", \"pl\")` returns `\"Cześć, Ann\"` → `test_app.py::test_pl`\n"
               "**Performer:** auto\n**Proof:** `python -m unittest test_app` → `OK`\n\n"
               "### M2 — wygląd\n**Kind:** proof\nStrona.\n**No tests:**\n"
               "**Performer:** user (blocking)\n**Manual check:** open `index.html`; the greeting is centred\n"
               "**Proof:** AC-01\n")
        text = (plan(old).replace("**Status:** open",
                                  "**Status:** open\n**Source:** loc/inbox/done/001-brainstorm-fourier.md")
                + "\n## Plan gate\n- round 1: skan czysty\n\n## Resolution\n")
        code, out = self.run_check(text, ready=True)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.run_check(text)[0], 1, "without --ready the old lines are format issues")

    def test_ready_needs_a_recorded_gate(self):
        for record in ("", "<zapis rund bramki: runda, wynik `check_plan.py`>\n"):
            with self.subTest(record=record):
                code, out = self.run_check(self.ready_plan(record), ready=True)
                self.assertEqual(code, 1)
                self.assertIn("## Plan gate records no round", self.problems(out))
        done = self.ready_plan("- round 1: skan czysty, krytyk bez uwag blokujących\n")
        code, out = self.run_check(done, ready=True)
        self.assertEqual(code, 0, out)
        code, out = self.run_check(self.ready_plan(""))
        self.assertEqual(code, 0, out)

    def test_a_plan_from_a_brainstorm_names_its_decisions(self):
        brainstorm = ("# 001 — Fourier\n\n## Decisions\n- B-01 — FFT first.\n- ~~B-02 — DCT.~~ → replaced by B-03\n"
                      "- B-03 — Windowing.\n\n## Open\n")
        files = {"loc/inbox/001-brainstorm-fourier.md": brainstorm}
        base = plan("### M1 — x\n")
        for source, ok in (("loc/inbox/001-brainstorm-fourier.md", False),
                           ("loc/inbox/001-brainstorm-fourier.md B-02", False),
                           ("loc/inbox/001-brainstorm-fourier.md B-01, B-03", True)):
            with self.subTest(source=source):
                text = base.replace("**Status:** open", f"**Status:** open\n**Source:** {source}")
                code, out = self.run_check(text, contents=files)
                self.assertEqual(code == 0, ok, out)
                if not ok:
                    self.assertIn("names no decision of 001-brainstorm-fourier.md", self.problems(out))

    def test_a_plan_from_a_brainstorm_copies_its_criteria(self):
        brainstorm = ("# 001 — Fourier\n\n## Decisions\n- B-01 — FFT first.\n- B-02 — Windowing.\n\n"
                      "## Acceptance criteria\n- AC-07 (B-01): the FFT of a sine has one peak\n"
                      "- AC-08 (B-02, B-05): the window is Hann\n\n## Open\n")
        files = {"loc/inbox/001-brainstorm-fourier.md": brainstorm}
        base = plan("### M1 — x\n")
        base = base.replace("**Status:** open", "**Status:** open\n**Source:** loc/inbox/001-brainstorm-fourier.md B-01")
        code, out = self.run_check(base, contents=files)
        self.assertEqual(code, 1)
        self.assertIn("AC-07 of 001-brainstorm-fourier.md belongs to a decision this plan covers", self.problems(out))
        self.assertNotIn("AC-08", self.problems(out))
        copied = base.replace("- AC-01:", "- AC-07 (B-01): the FFT of a sine has one peak\n- AC-01:")
        code, out = self.run_check(copied, contents=files)
        self.assertEqual(code, 0, out)

    def test_ready_refuses_a_plan_that_needs_rework(self):
        text = self.ready_plan("- round 1: ok\n").replace("**Status:** open", "**Status:** needs rework (format 6)")
        code, out = self.run_check(text, ready=True)
        self.assertEqual(code, 1)
        self.assertIn("rework it first: /masterskills:loc-planning", self.problems(out))

    def test_a_second_plan_from_a_stuck_file_needs_the_user(self):
        # poe: stuck 017 became plan 024, which got stuck again; the ladder allows one new plan.
        stuck = "# 017 — x — stuck gates\n\n**Type:** stuck\n**Replanned:** 024\n\n## final-review\n"
        files = {"loc/inbox/done/017-stuck-x.md": stuck}
        base = plan("### M1 — x\n")
        base = base.replace("**Status:** open", "**Status:** open\n**Source:** loc/inbox/done/017-stuck-x.md")
        for text, ok in ((base, False),
                         (base.replace("# 007", "# 024", 1), True),
                         (base.replace("**Status:** open", "**Status:** open\n**Approved by user:** 2026-11-25 — "
                                       "plan it once more"), True)):
            with self.subTest(text=text[:40]):
                code, out = self.run_check(text, contents=files)
                self.assertEqual(code == 0, ok, out)
                if not ok:
                    self.assertIn("already replanned as plan 024", self.problems(out))
        approved = stuck.replace("024\n", "024\n**Approved by user:** 2026-11-25 — once more\n", 1)
        code, out = self.run_check(base, contents={"loc/inbox/done/017-stuck-x.md": approved})
        self.assertEqual(code, 0, out)

    def test_ready_needs_the_project_frame(self):
        # The analysed project ran for a week on the empty template plus a Decisions list.
        done = self.ready_plan("- round 1: ok\n")
        empty = "# PRD\n\n## Goal\n<what this project is for>\n\n## Decisions\n- D-01: x\n"
        code, out = self.run_check(done, ready=True, prd=empty)
        problems = self.problems(out)
        self.assertEqual(code, 1)
        self.assertIn("project frame missing: loc/PRD.md ## Goal, loc/PRD.md ## Core idea, loc/PRD.md ## Scenarios",
                      problems)
        self.assertIn("frame.md", problems)

    def test_ready_needs_the_input_closed(self):
        text = self.ready_plan("- round 1: skan czysty\n")
        code, out = self.run_check(text, ready=True, files=("loc/inbox/001-brainstorm-fourier.md",))
        self.assertEqual(code, 1)
        self.assertIn("input loc/inbox/001-brainstorm-fourier.md is still open", self.problems(out))
        code, out = self.run_check(text, ready=True, files=("loc/inbox/done/001-brainstorm-fourier.md",))
        self.assertEqual(code, 0, out)
        # brainstorm_close.py marked this plan's decisions; others still wait for a plan
        marked = {"loc/inbox/001-brainstorm-fourier.md": "## Decisions\n- B-01 — x → plan 007\n- B-02 — y\n\n"
                  "## Not planned\n- B-08 — a mascot (not planned)\n"}
        code, out = self.run_check(text, ready=True, contents=marked)
        self.assertEqual(code, 0, out)

    def test_ready_takes_a_user_file_when_its_entries_name_the_plan(self):
        text = self.ready_plan("- round 1: ok\n").replace("001-brainstorm-fourier", "001-U-user-plan-004-export")
        self.assertIn("001-U-user-plan-004-export.md", text)
        name = "loc/inbox/001-U-user-plan-004-export.md"
        code, out = self.run_check(text, ready=True, contents={name: "## Errors\n- `app.py:4` — drops a row\n"})
        self.assertEqual(code, 1)
        self.assertIn(f"input {name} is still open", self.problems(out))
        taken = {name: "## Errors\n- `app.py:4` — drops a row → plan 007\n- `b.py:1` — waits\n"}
        code, out = self.run_check(text, ready=True, contents=taken)
        self.assertEqual(code, 0, out)

    def test_ready_finds_the_input_by_number(self):
        text = self.ready_plan("- round 1: skan czysty\n")
        code, out = self.run_check(text, ready=True, files=("loc/inbox/001-U-brainstorm-fourier.md",))
        self.assertEqual(code, 1)
        self.assertIn("input loc/inbox/001-U-brainstorm-fourier.md is still open", self.problems(out))

    def test_expanded_plugin_path_fails(self):
        for path in (f"{ROOT.as_posix()}/templates/loc/TEST-PLAN.md", str(ROOT / "templates" / "loc" / "TEST-PLAN.md")):
            with self.subTest(path=path):
                code, out = self.run_check(plan(SUITE.format(path=path)))
                self.assertEqual(code, 1)
                self.assertIn("plugin path in the plan", self.problems(out))
                self.assertIn("write `${CLAUDE_PLUGIN_ROOT}/templates/loc/TEST-PLAN.md`", self.problems(out))

    def test_missing_plugin_path_fails(self):
        """A weak model fixed the prefix wrongly; the path must exist in the plugin."""
        code, out = self.run_check(plan(SUITE.format(path="${CLAUDE_PLUGIN_ROOT}/masterskills/templates/loc/TEST-PLAN.md")))
        self.assertEqual(code, 1)
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/masterskills/templates/loc/TEST-PLAN.md does not exist", self.problems(out))
        self.assertIn("write `${CLAUDE_PLUGIN_ROOT}/templates/loc/TEST-PLAN.md`", self.problems(out))

    def test_plugin_root_variable_passes(self):
        code, out = self.run_check(plan(SUITE.format(path="${CLAUDE_PLUGIN_ROOT}/templates/loc/TEST-PLAN.md")))
        self.assertEqual(code, 0, out)


REVIEW = """# 003 — Review of the greeting

**Type:** review
**Status:** open
**Created:** 2026-10-16 10:00
**Source:** HEAD

## Scope
app.py

## Findings
- **[Blocking]** `app.py:3` — one chain for both axes → two FFTs
- **[Non-blocking]** `app.py:28` — the error display is never updated → compute RMS
- **[Suggestion]** `app.py:90` — `trail.shift()` is O(n) → ring buffer
- **[Non-blocking]** `app.py:40` — the button does nothing → draw the path

## Resolution
{resolution}
"""

REVIEWED_PLAN = """# 004 — Fix the review

**Type:** plan
**Status:** open
**Source:** {source}

## Goal
The review findings are fixed.

## Acceptance criteria
- AC-01: `two_chains()` keeps x and y apart

## Out of scope
- Input findings without a fix verdict: ## Review notes.

## Not defended against
- none

## Code context
- `app.py:3`

## Milestones

### M1 — two chains
Fixes 003 #1.{extra}

## Review traceability
### loc/inbox/003-review-greeting.md
- 003 #1: fix → AC-01
- 003 #2: enough — cosmetic
- 003 #3: out of scope — a suggestion
- 003 #4: fix → AC-01

## Risks and decisions
- none

## Review notes
{notes}
"""

ALL_NOTES = ("- enough (planning): 003 #2 `app.py:28` — no display. Reason: cosmetic [Goal 1]\n"
             "- suggestion (planning): 003 #3 `app.py:90` — O(n) shift\n")


class PlanNameTest(unittest.TestCase):
    run_check = CheckPlanTest.run_check
    problems = CheckPlanTest.problems
    GOOD = plan("### M1 — powitanie\n")

    def test_name_has_the_difficulty(self):
        for name, ok in (("007-plan-powitania.md", False), ("007-plan-easy-powitania.md", False),
                         ("007-plan-2-hard-powitania.md", True), ("007-plan-1-medium-x.md", True),
                         ("007-plan-1-easy.md", False), ("007-plan-1-powitania.md", False)):
            with self.subTest(name=name):
                code, out = self.run_check(self.GOOD, name=name)
                self.assertEqual("file name" in self.problems(out), not ok, out)

    def test_ready_accepts_old_names(self):
        code, out = self.run_check(self.GOOD, name="007-plan-powitania.md", ready=True)
        self.assertNotIn("file name", self.problems(out))

    def test_planning_names_the_difficulty(self):
        text = (ROOT / "skills" / "loc-planning" / "references" / "plan.md").read_text(encoding="utf-8")
        self.assertIn('--slug "<group>-<difficulty>-<topic>"', text)


class ReviewSourceTest(unittest.TestCase):
    """A plan made from a review accounts for every finding of that review."""

    def run_plan(self, notes: str, extra: str = "", resolution: str = "<empty until handled>",
                 folder: str = "loc/inbox") -> tuple:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, directory, True)
        review = directory / folder / "003-review-greeting.md"
        review.parent.mkdir(parents=True)
        review.write_text(REVIEW.format(resolution=resolution), encoding="utf-8")
        path = directory / "loc" / "inbox" / "004-plan-1-easy-fix.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        source = f"{folder}/003-review-greeting.md"
        path.write_text(REVIEWED_PLAN.format(source=source, notes=notes, extra=extra), encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "check_plan.py"), str(path)],
                                capture_output=True, text=True, encoding="utf-8", cwd=directory, env=env)
        out = json.loads(result.stdout)
        return result.returncode, "\n".join(issue["problem"] for issue in out["issues"])

    def test_unjudged_finding_fails(self):
        code, problems = self.run_plan(ALL_NOTES)
        self.assertEqual(code, 1)
        self.assertIn("003 #4", problems)
        self.assertIn("judge", problems)
        self.assertNotIn("003 #2", problems)

    def test_every_finding_accounted_passes(self):
        code, problems = self.run_plan(ALL_NOTES, resolution="- 003 #4 already fixed in `app.py:40`")
        self.assertEqual(code, 0, problems)
        code, problems = self.run_plan(ALL_NOTES, extra=" Also 003 #4.")
        self.assertEqual(code, 0, problems)

    def test_suggestion_in_milestone_fails(self):
        code, problems = self.run_plan(ALL_NOTES, extra=" Also 003 #4 and 003 #3.")
        self.assertEqual(code, 1)
        self.assertIn("003 #3", problems)
        self.assertIn("Suggestion", problems)

    def test_review_in_done_is_found(self):
        code, problems = self.run_plan(ALL_NOTES, folder="loc/inbox/done")
        self.assertEqual(code, 1)
        self.assertIn("003 #4", problems)


class DecisionQuestionTest(unittest.TestCase):
    """A decision the plan proposes waits in a question file, not only in the report."""

    def run_plan(self, risks: str, prd: str = "## Decisions\n- D-02: one URL per thread. Reason: x. (2026-10-01)\n",
                 fragment: str = "", contents: dict = None) -> tuple:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, directory, True)
        (directory / "loc").mkdir()
        (directory / "loc" / "PRD.md").write_text("# PRD\n\n" + prd, encoding="utf-8")
        for rel, body in (contents or {}).items():
            (directory / rel).parent.mkdir(parents=True, exist_ok=True)
            (directory / rel).write_text(body, encoding="utf-8")
        text = plan("### M1 — opis\n")
        text = text.replace("## Risks and decisions\nBrak.\n", f"## Risks and decisions\n{risks}\n{fragment}")
        path = directory / "007-plan-1-easy-powitania.md"
        path.write_text(text, encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "check_plan.py"), str(path)],
                                capture_output=True, text=True, encoding="utf-8", cwd=directory, env=env)
        out = json.loads(result.stdout)
        return result.returncode, "\n".join(issue["problem"] for issue in out["issues"])

    def test_new_decision_without_a_question_fails(self):
        code, problems = self.run_plan("- D-05 (proposed): the rule lives in sources.json.")
        self.assertEqual(code, 1)
        self.assertIn("D-05 not in loc/PRD.md", problems)
        self.assertIn("scripts/frame_draft.py", problems)

    def test_question_name_without_an_answer_fails(self):
        code, problems = self.run_plan("- D-05 (proposed) → loc/inbox/018-question-decisions.md.")
        self.assertEqual(code, 1)
        self.assertIn("018-question-decisions.md has no answered ## Resolution", problems)
        self.assertIn("dependent work stays blocked", problems)

    def test_unanswered_question_file_blocks_the_proposed_decision(self):
        question = "# 018 — Decision\n\n## Resolution\n<empty until answered>\n"
        code, problems = self.run_plan(
            "- D-05 (proposed) → loc/inbox/018-question-decisions.md.",
            contents={"loc/inbox/018-U-question-decisions.md": question})
        self.assertEqual(code, 1)
        self.assertIn("018-U-question-decisions.md has no answered ## Resolution", problems)

    def test_answered_question_settles_the_proposed_decision(self):
        # Historical Interim text remains readable; the answer, never that old option, is the basis.
        question = "# 018 — Decision\n\n## Interim\nA\n\n## Resolution\nB, chosen by the user.\n"
        for folder in ("loc/inbox", "loc/inbox/done"):
            with self.subTest(folder=folder):
                code, problems = self.run_plan(
                    "- D-05 (proposed) → loc/inbox/018-question-decisions.md.",
                    contents={f"{folder}/018-question-decisions.md": question})
                self.assertEqual((code, problems), (0, ""))

    def test_answer_for_one_decision_does_not_support_another(self):
        question = "# 018 — D-05\n\n## Resolution\nD-05 accepted by the user.\n"
        code, problems = self.run_plan(
            "- D-05 (proposed) → loc/inbox/018-question-decisions.md.\n"
            "- D-06 (proposed): a different decision without a basis.",
            contents={"loc/inbox/018-question-decisions.md": question})
        self.assertEqual(code, 1)
        self.assertIn("D-06 not in loc/PRD.md", problems)
        self.assertNotIn("D-05", problems)

    def test_recorded_or_moved_decision_passes(self):
        code, problems = self.run_plan("- D-02 stays.")
        self.assertEqual(code, 0, problems)
        code, problems = self.run_plan("- D-02 stays.", fragment="## PRD fragment\n- D-01: old line.\n")
        self.assertEqual(code, 0, problems)


class MilestoneLimitTest(unittest.TestCase):
    run_check = CheckPlanTest.run_check
    problems = CheckPlanTest.problems

    def milestones(self, count: int, first: int = 1) -> str:
        return "".join(f"### M{n} — part {n}\n"
                       for n in range(first, first + count))

    def over(self, difficulty: str, count: int, ready: bool = False) -> bool:
        body = self.milestones(count)
        code, out = self.run_check(plan(body), name=f"007-plan-1-{difficulty}-x.md", ready=ready)
        return "milestones, the limit" in self.problems(out)

    def test_limit_follows_the_difficulty(self):
        # Milestones cost no review of their own since loc/ format 6, so a plan may hold more (022 B-15).
        for difficulty, count, over in (("hard", 13, True), ("hard", 12, False), ("easy", 24, False),
                                        ("easy", 25, True), ("medium", 17, True), ("medium", 16, False)):
            with self.subTest(difficulty=difficulty, count=count):
                self.assertEqual(self.over(difficulty, count), over)

    def test_ready_skips_the_limit(self):
        self.assertFalse(self.over("hard", 14, ready=True))

    def test_planning_states_the_limits(self):
        text = (ROOT / "skills" / "loc-planning" / "references" / "plan.md").read_text(encoding="utf-8")
        self.assertIn("One input goes to one plan", text)
        self.assertIn("a plan has no minimum size", text)
        self.assertIn("A `join` note", text)

    def test_a_second_open_plan_from_the_same_input_gets_a_join_note(self):
        # Two plans from one brainstorm each paid a gate, a review and a journal (B-25).
        body = self.milestones(1).replace("### M1", "**Source:** loc/inbox/005-brainstorm-x.md\n\n### M1", 1)
        other = "# 008 Other\n**Source:** loc/inbox/005-brainstorm-x.md, B-02\n"
        code, out = self.run_check(plan(body), contents={"loc/inbox/008-plan-1-easy-other.md": other})
        self.assertEqual(code, 0, self.problems(out))
        self.assertEqual([note["plan"] for note in out.get("notes", [])], ["008-plan-1-easy-other.md"])
        self.assertEqual(out["notes"][0]["note"], "join")
        apart = other.replace("005-brainstorm-x", "006-brainstorm-y")
        code, out = self.run_check(plan(body), contents={"loc/inbox/008-plan-1-easy-other.md": apart})
        self.assertNotIn("notes", out)


if __name__ == "__main__":
    unittest.main()
