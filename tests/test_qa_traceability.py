"""Every accepted review finding is traced: plan -> requirement -> a current result (035 B-13, PRD 4.2.5, 4.4.4)."""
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

REVIEW = """# 003 — Review

**Type:** review
**Status:** done

## Findings
- **[Blocking]** `app.py:3` — one chain → two FFTs [code-review] Judge: fix — a wrong result
- **[Non-blocking]** `app.py:28` — CLOSED display → RMS [code-review] Judge: enough — cosmetic
- **[Non-blocking]** `app.py:40` — ASKED button → draw [code-review] Judge: question — whose choice
- **[Suggestion]** `app.py:90` — LATER shift → ring buffer [rubber-duck] Judge: fix — slow

## Resolution
"""
TRACE = """### loc/inbox/003-review-app.md
- 003 #1: fix → AC-01
- 003 #2: enough — cosmetic
- 003 #3: question — loc/inbox/done/005-question-button.md
- 003 #4: out of scope — in plan 008
"""
PLAN = """# 007 — Fix the review

**Type:** plan
**Status:** open
**Source:** loc/inbox/003-review-app.md

## Goal
The review findings are fixed.

## Acceptance criteria
- AC-01 (003 #1): `two_chains()` keeps x and y apart

## Out of scope
- Input findings without a fix verdict: ## Review notes.

## Not defended against
- none

## Code context
- `app.py:3`

## Milestones

### M1 — two chains
Fixes 003 #1.

{trace}
## Risks and decisions
- none

## Review notes
- enough (planning): 003 #2 `app.py:28` — no display. Reason: only cosmetic here
- enough (planning): 003 #3 `app.py:40` — the button. Reason: the user said no
- suggestion (planning): 003 #4 `app.py:90` — O(n) shift
"""
ITEM = """# 007 — Findings

## F1
**Status:** tested
**Verdict:** fix — a wrong result
**Where:** app.py:3
**What:** one chain
**Source:** code-review; 003 #1
**Evidence:** `app.py:3` builds one chain
**Requirement:** AC-01
**Test:** tests/test_app.py::test_chains
**Result:** `python -m unittest tests.test_app` → `Ran 3 tests … OK`
"""
FINDINGS = "loc/state/007-findings.md"


class TraceabilityTest(unittest.TestCase):
    def project(self, trace: str = TRACE, findings: str = ITEM, answer: str = "A, 2026-12-31.", **state) -> Path:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, project, True)
        plan = PLAN.format(trace=f"## Review traceability\n{trace}\n" if trace else "")
        data = {"plan": "loc/inbox/007-plan-1-easy-fix.md", "mode": "agent", "milestone": 1, "phase": "journal",
                "milestones": [{"id": "M1", "status": "done", "start": "abc1234", "end": "def5678"}],
                "gates": {"review": {"rounds": 1, "passed": True, "findings": FINDINGS}, "qa": {"rounds": 1, "passed": True}},
                "deviations": [], "next_action": "Write the diary entry", "updated": "2026-12-31 10:00",
                "independent_tests_saved": {"at": "2026-12-31 09:00:00", "tests": ["tests/test_app.py"]},
                "first_reads": {FINDINGS: "2026-12-31 09:01:00", "loc/inbox/003-review-app.md": "2026-12-31 09:02:00"}}
        data.update(state)
        for rel, text in {"loc/inbox/003-review-app.md": REVIEW, data["plan"]: plan, FINDINGS: findings,
                          "loc/inbox/done/005-question-button.md": f"# 005\n\n## Resolution\n{answer}\n",
                          "loc/state/007.json": json.dumps(data)}.items():
            (project / rel).parent.mkdir(parents=True, exist_ok=True)
            (project / rel).write_text(text, encoding="utf-8")
        return project

    def script(self, project: Path, name: str, *args) -> str:
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / name), *args], cwd=project,
                                capture_output=True, text=True, encoding="utf-8",
                                env={**os.environ, "CLAUDE_PROJECT_DIR": str(project)})
        self.assertIn(result.returncode, (0, 1), result.stderr)
        return result.stdout

    def plan_problems(self, trace: str, answer: str = "A, 2026-12-31.", *args) -> str:
        project = self.project(trace, answer=answer)
        out = json.loads(self.script(project, "check_plan.py", "loc/inbox/007-plan-1-easy-fix.md", *args))
        return "\n".join(issue["problem"] for issue in out["issues"])

    def state_problems(self, findings: str = ITEM, trace: str = TRACE, **state) -> str:
        out = json.loads(self.script(self.project(trace, findings, **state), "check_state.py", "loc/state/007.json"))
        return "\n".join(out["problems"])

    def test_a_plan_names_every_finding_of_its_review(self):
        self.assertEqual(self.plan_problems(TRACE), "")
        for trace, problem in (
                ("", "## Review traceability does not name loc/inbox/003-review-app.md"),
                (TRACE.replace("- 003 #2: enough — cosmetic\n", ""), "003 #2 is missing"),
                (TRACE + "- 003 #2: enough — twice\n", "003 #2 is there twice"),
                (TRACE + "- 003 #9: enough — no such line\n", "003 #9: the review has no such finding"),
                (TRACE.replace("fix → AC-01", "fix"), "003 #1: expected"),
                (TRACE.replace("AC-01", "AC-07"), "003 #1: the plan has no AC-07"),
                (TRACE.replace("fix → AC-01", "enough — not worth it"), "003 #1: the judge said `fix`"),
                (TRACE.replace("out of scope — in plan 008", "out of scope"), "003 #4: expected"),
                (TRACE.replace("005-question", "006-question"), "003 #3: no answered question file"),
                (TRACE.replace("fix → AC-01", "maybe — later"), "003 #1: expected")):
            self.assertIn(problem, self.plan_problems(trace), problem)
        self.assertIn("003 #3: no answered question file", self.plan_problems(TRACE, ""))

    def test_an_older_plan_without_the_section_still_runs(self):
        self.assertNotIn("traceability", self.plan_problems("", "A, 2026-12-31.", "--ready"))

    def test_qa_reads_only_the_accepted_findings_of_a_named_review(self):
        for trace in (TRACE, ""):  # an older plan: the ones its milestones cite
            out = self.script(self.project(trace, phase="qa"), "qa_state.py", "read", "--plan", "007", "--review", "003")
            self.assertIn("003 #1", out)
            self.assertIn("one chain", out)
            for closed in ("CLOSED", "ASKED", "LATER"):
                self.assertNotIn(closed, out)
        project = self.project(phase="qa", independent_tests_saved=None, first_reads={})
        blind = self.script(project, "qa_state.py", "plan", "--plan", "007")
        self.assertIn("two_chains", blind)
        self.assertNotIn("cosmetic", blind)

    def test_every_accepted_finding_has_a_requirement_and_a_current_result(self):
        self.assertEqual(self.state_problems(), "")
        for field in ("Requirement", "Result"):
            text = "\n".join(line for line in ITEM.splitlines() if not line.startswith(f"**{field}:**"))
            self.assertIn(f"F1: tested needs '{field.lower()}'", self.state_problems(text))
        self.assertIn("'requirement' names no AC-NN of the plan", self.state_problems(ITEM.replace("AC-01", "AC-09")))
        # An earlier finding merged with nothing and tested by nothing is not covered.
        self.assertIn("003 #1 of the plan's ## Review traceability is in no finding",
                      self.state_problems(ITEM.replace("; 003 #1", "")))
        self.assertIn("003 #1 of the plan's ## Review traceability is in no finding", self.state_problems("# 007\n\nNone.\n"))
        self.assertIn("003 #1 is accepted, it cannot be closed", self.state_problems(
            ITEM.replace("fix — a", "enough — a").replace("Status:** tested", "Status:** closed")))
        unread = {FINDINGS: "2026-12-31 09:01:00"}
        self.assertIn("'first_reads' does not name the review 003", self.state_problems(first_reads=unread))
        self.assertEqual(self.state_problems(ITEM.replace("; 003 #1", ""), phase="qa"), "")  # still to come
        self.assertEqual(self.state_problems(ITEM.replace("; 003 #1", ""), trace="", first_reads=unread), "")  # older plan

    def test_a_manual_check_is_a_result_too(self):
        manual = ITEM.replace("Status:** tested", "Status:** untested").replace(
            "**Test:** tests/test_app.py::test_chains", "**Note:** only a real screen shows it").replace(
            "`python -m unittest tests.test_app` → `Ran 3 tests … OK`", "review clean; for a person: loc/inbox/009-U-user-x.md")
        self.assertEqual(self.state_problems(manual), "")

    def test_the_texts_keep_the_rules(self):
        read = lambda rel: (ROOT / rel).read_text(encoding="utf-8")  # noqa: E731
        self.assertIn("## Review traceability", read("templates/loc/inbox/plan.md"))
        self.assertIn("`## Review traceability`", read("skills/loc-planning/references/plan.md"))
        findings = read("skills/loc-qa/references/findings.md")
        for part in ("qa_state.py read --plan <NNN> --review", "one finding with both sources",
                     "never search other reviews", "never judge it again", "**Requirement:**", "**Result:**",
                     "A new defect you find"):
            self.assertIn(part, findings)


if __name__ == "__main__":
    unittest.main()
