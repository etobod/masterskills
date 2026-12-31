#!/usr/bin/env python3
"""Mechanical gate for a plan file: no open questions, no checks inside a milestone.

Checks, in order:
  - the required sections exist (Goal, Acceptance criteria, Out of scope, Not
    defended against, Code context, Milestones, Risks and decisions), and `Not
    defended against` has at least one `- ` line (`- none` when the code defends
    against everything);
  - `## Acceptance criteria` lists at least one criterion, each
    `- AC-NN[ (<source>)]: <a check that can be seen as done or not>`; QA tests
    them at the plan's end (loc/ format 6: no tests are planned or written
    before the code, so a milestone has no `**Criteria:**`);
  - no forbidden phrase that marks an undecided plan ("do ustalenia", "TODO"...),
    outside inline code and outside the `## Plan gate`, `## Review notes`, `## PRD fragment`
    and `## Resolution` sections, which record history rather than instructions, and the
    `## User's section`, the human's scratchpad, which no check reads;
  - no unfilled template placeholder such as `<co powstaje>`;
  - milestones (`### ` headings under `## Milestones`) are counted; a milestone holds no
    check: no `**Proof:**`, `**Performer:**` or `**No tests:**` line (older plans had them;
    `--ready` lets them through and the orchestrator does not run them): the plan's QA step
    checks everything once, at its end; a `**Manual check:**` line names what the user looks
    at, put in the To look at part of the plan's U file at its end;
  - `**Kind:**`, when present, is `build` (the default) or `search`; a search milestone
    has `**Metric:**`, `**Target:**` (`>= <n>` or `<= <n>`), `**Budget:**` (a number; over 50
    only with `user approved <date>`), `**Give up:**`, `**May change:**`, `**Measure:**` and
    `**Hold-out:**`, and its one proof is `search_log.py --check` → `ok` (the measurement is
    the search itself);
  - `divergent` is no milestone: loc-planning makes that choice before the plan, which builds the pick;
  - a plan whose `**Source:**` names a `review` (in `loc/inbox/` or `done/`)
    accounts for each of its findings (`NNN #n`, numbered in `## Findings`
    order): Blocking and Non-blocking ones in a milestone (the judge's `fix`)
    or an `enough` line in `## Review notes`; Suggestion and Unrealistic ones
    only in `## Review notes`; either may instead be under the review's
    `## Resolution` when already fixed;
  - a plan whose `**Source:**` names a `brainstorm` names at least one of its
    current decisions (`B-NN`), the ones it covers (`brainstorm_close.py`), and
    copies each of its acceptance criteria tied to a covered decision (same `AC-NN`);
  - a plan whose `**Source:**` names a `stuck` file already replanned as another
    plan (`**Replanned:** NNN`) has `**Approved by user:** <date> — <words>`;
  - with `--ready` (before execution): `## Plan gate` records a round, the
    input file named in `**Source:**` is no longer open in `loc/inbox/`, and
    the plan is not `**Paused:**` by a `quick` and not `**Status:** needs rework` (an older format's plan,
    reworked by `loc-planning <NNN>` first);
  - the file name gives the queue group and the difficulty,
    `NNN-plan-<group>-<easy|medium|hard>-<topic>.md` (`scripts/plan_queue.py`),
    and the plan has at most 24 (`easy`), 16 (`medium`) or 12 (`hard`) milestones
    (neither with `--ready`: plans written before the rule still run);
  - every `D-NN` the plan names is in `loc/PRD.md` or the plan's `## PRD fragment`,
    or has an answered `NNN-question-…` as its basis; an unanswered question blocks
    the dependent plan;
  - no expanded path of this plugin: a plan names plugin files as
    `${CLAUDE_PLUGIN_ROOT}/...`, so it still works on another machine.

Prints JSON {"plan", "ok", "milestones", "issues": [{"line", "problem"}]}.
Exit code 0 when ok, 1 when there are issues, 2 when the file cannot be read.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import frame  # noqa: E402
from inbox_summary import answered  # noqa: E402
from qa_state import traceability  # noqa: E402

REQUIRED = ["Goal", "Acceptance criteria", "Out of scope", "Not defended against", "Code context", "Milestones", "Risks and decisions"]
DEFENCE = "Not defended against"
HISTORY = {"Plan gate", "Review notes", "Review traceability", "PRD fragment", "Resolution", "User's section"}
FORBIDDEN = [
    "do ustalenia", "do decyzji", "do rozstrzygnięcia", "do sprawdzenia", "sprawdzić, czy",
    "zobaczymy", "jeśli się okaże", "ewentualnie", "być może", "prawdopodobnie",
    "TODO", "TBD", "to be decided", "to be determined", "to be confirmed", "to be checked", "we will see",
    "if it turns out", "maybe", "perhaps", "probably", "???",
]
PHRASE = re.compile(
    "|".join(r"(?<!\w)" + re.escape(p) + (r"(?!\w)" if p[-1].isalnum() else "") for p in FORBIDDEN),
    re.IGNORECASE,
)
PLACEHOLDER = re.compile(
    r"<(what |who or what|name|file:line|command|expected|a risk|a check|optional|deliberately|empty until|test file)[^>]*>"
)
CODE = re.compile(r"`[^`]*`")
COMMENT = re.compile(r"<!--.*?-->", re.S)
PROOF = re.compile(r"^\*\*Proof:\*\*")
CRITERIA = re.compile(r"^\*\*Criteria:\*\*")
ACCEPTANCE = "Acceptance criteria"
AC_LINE = re.compile(r"^- (?P<id>AC-\d{2,})(?: \([^)]*\))?: \S")
PERFORMER = re.compile(r"^\*\*Performer:\*\*\s*(?P<value>.*?)\s*$")
MANUAL_CHECK = re.compile(r"^\*\*Manual check:\*\*")
KIND = re.compile(r"^\*\*Kind:\*\*\s*(?P<value>.*?)\s*$")
SEARCH_FIELDS = ["Metric", "Quick metric", "Baseline", "Target", "Budget", "Give up", "May change", "Measure", "Hold-out"]
SEARCH_FIELD = re.compile(r"^\*\*(?P<key>" + "|".join(SEARCH_FIELDS)
                          + r"):\*\*\s*(?P<value>.*?)\s*$")
SEARCH_TARGET = re.compile(r"^`?\s*(>=|<=|≥|≤)\s*-?\d+(\.\d+)?\s*%?\s*`?$")
SEARCH_BUDGET = re.compile(r"^(?P<n>\d+)\b(?P<rest>.*)$")
BUDGET_LIMIT = 50
USER_APPROVED = re.compile(r"user approved \d{4}-\d{2}-\d{2}")
NO_TESTS = re.compile(r"^\*\*No tests:\*\*\s*(?P<reason>.*?)\s*$")
CHECKABLE_PROOF = re.compile(r"^\*\*Proof:\*\*\s*`(?P<command>[^`]+)`\s*→\s*`[^`]+`")
GATE_RECORD = "Plan gate"
FINDING = re.compile(r"^- \*\*\[([^\]]+)\]\*\*")
NO_JUDGE = {"suggestion", "unrealistic", "low"}
INPUT = re.compile(r"\b\d{3,}-(?:U-)?(brainstorm|review|deferred|stuck|question|user)-[^\s`/\\)]+\.md\b")
PLUGIN_ROOT = Path(__file__).resolve().parent.parent


def plugin_roots() -> list:
    """Spellings of the plugin directory, normalised: `/` separators, lower case on Windows."""
    roots = {PLUGIN_ROOT.as_posix()}
    if os.environ.get("CLAUDE_PLUGIN_ROOT"):
        roots.add(os.environ["CLAUDE_PLUGIN_ROOT"].replace("\\", "/"))
    for root in list(roots):
        match = re.match(r"^([A-Za-z]):/(.*)$", root)
        if match:  # Git Bash spelling of a drive path
            roots.add(f"/{match.group(1)}/{match.group(2)}")
    return [normal(root.rstrip("/")) + "/" for root in roots]


PATH_END = re.compile(r"[\s`'\")\]]")
ROOT_VAR = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\s`'\")\]]+)")


def exists(rest: str) -> bool:
    """OpenCode installs skills next to the plugin directory, not inside it."""
    return (PLUGIN_ROOT / rest).exists() or (rest.startswith("skills/") and (PLUGIN_ROOT.parent / rest).exists())


def in_plugin(rest: str) -> str:
    """The shortest tail of `rest` that exists in the plugin, or `rest` itself."""
    parts = rest.rstrip(".,;:").split("/")
    for start in range(len(parts)):
        tail = "/".join(parts[start:])
        if tail and exists(tail):
            return tail
    return rest.rstrip(".,;:")


def plugin_path_problems(line: str, roots: list) -> list:
    """An expanded plugin path, or a `${CLAUDE_PLUGIN_ROOT}/...` path that does not exist.

    Each message gives the exact path to write: a weak model told only to
    "write it as ${CLAUDE_PLUGIN_ROOT}/..." replaced the wrong prefix.
    """
    problems, low = [], normal(line)
    for root in roots:
        at = low.find(root)
        if at >= 0:
            rest = PATH_END.split(line[at + len(root):].replace("\\", "/"), 1)[0]
            problems.append("plugin path in the plan: write `${CLAUDE_PLUGIN_ROOT}/" + in_plugin(rest)
                            + "`, so the plan works on another machine")
            return problems
    for match in ROOT_VAR.finditer(line):
        rest = match.group(1).rstrip(".,;:")
        if any(c in rest for c in "<*{") or exists(rest):
            continue
        fixed = in_plugin(rest)
        hint = f": write `${{CLAUDE_PLUGIN_ROOT}}/{fixed}`" if fixed != rest else ""
        problems.append(f"${{CLAUDE_PLUGIN_ROOT}}/{rest} does not exist in the plugin{hint}")
    return problems


def normal(text: str) -> str:
    text = text.replace("\\", "/")
    return text.lower() if os.name == "nt" else text


def check_milestone(name: str, performer, issues: list, tested: dict) -> None:
    """performer: (line number, value) or None; tested: what the milestone holds ("criteria": the
    line of an old `**Criteria:**`, "no_tests": (line, reason) or None, "proofs", "manual", "kind", "fields")."""
    kind = tested.get("kind")
    if kind is not None and kind[1] == "divergent":
        # The variants and the user's pick come before the plan, so no milestone builds on an unpicked one.
        issues.append({"line": kind[0], "problem": f"{name}: a divergent choice is made by loc-planning before "
                       "the plan (${CLAUDE_PLUGIN_ROOT}/skills/loc-planning/references/divergent.md); "
                       "the plan builds the user's pick; for an older plan, plan its input again "
                       "(a user's pick in its log counts)"})
        return
    if kind is not None and kind[1] not in ("build", "proof", "search"):
        issues.append({"line": kind[0], "problem": f"{name}: **Kind:** is build or search"})
    if kind is not None and kind[1] == "search":
        check_search(name, tested, issues)
        return
    if tested["criteria"]:
        issues.append({"line": tested["criteria"], "format": True, "problem": f"{name}: loc/ format 6 has no **Criteria:** in a "
                       "milestone: no test is written before the code; move each criterion to ## Acceptance "
                       "criteria as `- AC-NN: <check>` (QA tests them at the plan's end)"})
    # No check inside a milestone: the QA step checks the whole plan once, at its end.
    for line, what in ([(proof[0], "**Proof:**") for proof in tested.get("proofs", [])]
                       + ([(performer[0], "**Performer:**")] if performer else [])
                       + ([(tested["no_tests"][0], "**No tests:**")] if tested["no_tests"] else [])):
        issues.append({"line": line, "format": True, "problem": f"{name}: a milestone holds no check ({what}): "
                       "the QA step checks the whole plan once, at its end, against ## Acceptance criteria; "
                       "what only a person can see goes into **Manual check:**, which ends in the plan's U file"})


def check_acceptance(lines: list, issues: list) -> set:
    """`## Acceptance criteria`: [(line number, text)] → the AC ids; each line one criterion."""
    acs = set()
    for number, line in lines:
        text = COMMENT.sub("", line).strip()
        if not text:
            continue
        match = AC_LINE.match(text)
        if not match:
            issues.append({"line": number, "problem": "## Acceptance criteria: each line reads "
                           "'- AC-NN: <a check that can be seen as done or not>' (from a brainstorm: "
                           "'- AC-NN (B-NN): …'; added in a run: '- AC-NN (added in run): …')"})
        elif match.group("id") in acs:
            issues.append({"line": number, "problem": f"## Acceptance criteria: {match.group('id')} twice"})
        else:
            acs.add(match.group("id"))
    if not acs:
        issues.append({"line": 0, "format": True, "problem": "## Acceptance criteria lists no criterion: QA tests the plan "
                       "against them at its end ('- AC-01: `greet(\"Ann\", \"de\")` returns `\"Hallo, Ann\"`')"})
    return acs


def check_search(name: str, tested: dict, issues: list) -> None:
    """A search milestone: its fields, its budget and a proof that checks the search log."""
    fields = tested.get("fields", {})
    for key in SEARCH_FIELDS:
        if not fields.get(key, (0, ""))[1]:
            issues.append({"line": 0, "problem": f"{name}: a search milestone needs **{key}:** "
                           "(${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/search.md)"})
    if fields.get("Target", (0, ""))[1] and not SEARCH_TARGET.match(fields["Target"][1]):
        issues.append({"line": fields["Target"][0], "problem": f"{name}: **Target:** reads `>= <number>` "
                       "or `<= <number>`, e.g. `>= 80`"})
    budget = fields.get("Budget", (0, ""))
    if budget[1]:
        match = SEARCH_BUDGET.match(budget[1])
        if not match or int(match.group("n")) < 1:
            issues.append({"line": budget[0], "problem": f"{name}: **Budget:** is a number of iterations, "
                           f"{BUDGET_LIMIT} by default"})
        elif int(match.group("n")) > BUDGET_LIMIT and not USER_APPROVED.search(match.group("rest")):
            issues.append({"line": budget[0], "problem": f"{name}: a budget over {BUDGET_LIMIT} needs the "
                           "user's consent: '**Budget:** <n> — user approved <date>'"})
    for proof in tested.get("proofs", [])[:1]:
        if not ("search_log.py" in proof[1] and "--check" in proof[1]
                          and CHECKABLE_PROOF.match(proof[1])):
            issues.append({"line": proof[0], "problem": f"{name}: a search milestone's proof checks its log: "
                           "'**Proof:** `sh \"${CLAUDE_PLUGIN_ROOT}/scripts/py.sh\" scripts/search_log.py --check "
                           "--log loc/state/<NNN>/search-M<n>.md` → `ok`'"})
    if not tested.get("proofs"):
        issues.append({"line": 0, "problem": f"{name}: a search milestone needs its one **Proof:**, "
                       "`search_log.py --check <log>` → `ok`"})
    if len(tested.get("proofs", [])) > 1:
        issues.append({"line": tested["proofs"][1][0], "problem": f"{name}: a search milestone has one proof, "
                       "its log check"})


PROJECT = None  # set by a caller that checks plans of another project (migrate.py)


def project_dir() -> Path:
    return PROJECT or Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def check_ready(text: str, issues: list) -> None:
    """Planning finished: the gate is recorded, the input file is closed and the plan needs no rework."""
    status = re.search(r"^\*\*Status:\*\*\s*needs rework.*$", text, re.MULTILINE)
    if status:
        issues.append({"line": 0, "problem": f"{status.group(0).strip()}: the plan was written for an older "
                       "loc/ format; rework it first: /masterskills:loc-planning <its number>"})
    paused = re.search(r"^\*\*Paused:\*\*.*$", text, re.MULTILINE)
    if paused:
        issues.append({"line": 0, "problem": f"{paused.group(0).strip()}: a loc-debug run is doing its work; it gives the plan "
                       "back when it closes (quick_debug.py): /masterskills:loc-debug goes on with it"})
    section, record = None, []
    for line in text.splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
        elif section == GATE_RECORD and line.strip() and not re.match(r"^\s*(<.*>|<!--.*-->)\s*$", line):
            record.append(line)
    if not record:
        issues.append({"line": 0, "problem": f"## {GATE_RECORD} records no round: the plan never went "
                       "through the loc-planning gate; run loc-planning on it"})
    source = re.search(r"^\*\*Source:\*\*(.*)$", text, re.MULTILINE)
    own = re.match(r"#\s*(\d{3,})", text)
    for match in INPUT.finditer(source.group(1) if source else ""):
        number = match.group(0).split("-", 1)[0]
        for path in (project_dir() / "loc" / "inbox").glob(f"{number}-*.md"):
            if (match.group(1) in ("brainstorm", "user") and own  # what other plans or the user's answer wait for keeps it open
                    and f"→ plan {own.group(1)}" in path.read_text(encoding="utf-8", errors="replace")):
                continue
            issues.append({"line": 0, "problem": f"input loc/inbox/{path.name} is still open: loc-planning "
                           "did not close it (its step 7); run loc-planning on the plan"})


def sections_of(text: str) -> dict:
    """`## ` heading -> its lines."""
    result, section = {}, None
    for line in text.splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            result.setdefault(section, [])
        elif section:
            result[section].append(line)
    return result


def find_input(name: str):
    """By number: the file may have gained or lost its `U` since the plan named it."""
    number = name.split("-", 1)[0]
    for folder in ("inbox", "inbox/done"):
        for path in sorted((project_dir() / "loc" / folder).glob(f"{number}-*.md")):
            return path
    return None


def check_review(text: str, issues: list) -> None:
    """A plan made from a review accounts for every finding of it: the judge's `fix` in a milestone,
    its `enough` (or a suggestion, unrealistic) line in `## Review notes`, or `## Resolution` of the
    review for one already fixed. A finding that needs no judge never goes into a milestone."""
    source = re.search(r"^\*\*Source:\*\*(.*)$", text, re.MULTILINE)
    plan = sections_of(text)
    milestones = "\n".join(plan.get("Milestones", []))
    notes = plan.get("Review notes", [])
    for match in INPUT.finditer(source.group(1) if source else ""):
        path = find_input(match.group(0)) if match.group(1) == "review" else None
        if not path:
            continue
        number = match.group(0).split("-", 1)[0]
        review = sections_of(path.read_text(encoding="utf-8", errors="replace"))
        resolution = "\n".join(review.get("Resolution", []))
        findings = [line for line in review.get("Findings", []) if line.startswith("- ")]
        for index, line in enumerate(findings, 1):
            ref = f"{number} #{index}"
            cited = re.compile(rf"\b{re.escape(ref)}(?!\d)")
            category = FINDING.match(line)
            category = category.group(1).strip() if category else "Non-blocking"
            judged = category.lower() not in NO_JUDGE
            in_milestone = bool(cited.search(milestones))
            noted = [note for note in notes if cited.search(note)]
            if not judged and in_milestone:
                issues.append({"line": 0, "problem": f"review {ref} is a {category}: it never goes into a "
                               f"milestone; record it in ## Review notes as `- {category.lower()} (planning): "
                               f"{ref} …`"})
            elif not (in_milestone or noted or cited.search(resolution)):
                issues.append({"line": 0, "problem": (
                    f"review {ref} ({category}) is not accounted for: give the Blocking and Non-blocking "
                    f"findings of {match.group(0)} to the judge agent; `fix` → a milestone citing {ref}, "
                    f"`enough` → `- enough (planning): {ref} … Reason: …` in ## Review notes"
                    if judged else
                    f"review {ref} ({category}) is not accounted for: record it in ## Review notes as "
                    f"`- {category.lower()} (planning): {ref} …`")})


def check_traceability(text: str, issues: list) -> None:
    """`## Review traceability` names each source review and every finding of it: loc-qa reads the accepted ones."""
    def issue(problem: str) -> None:
        issues.append({"line": 0, "format": True, "problem": f"## Review traceability: {problem}"})

    source = re.search(r"^\*\*Source:\*\*(.*)$", text, re.MULTILINE)
    traced = traceability(text) or []
    own = set(AC_ID.findall("\n".join(sections_of(text).get(ACCEPTANCE, []))))
    named = "\n".join(sections_of(text).get("Review traceability", []))
    for match in INPUT.finditer(source.group(1) if source else ""):
        path = find_input(match.group(0)) if match.group(1) == "review" else None
        if not path:
            continue
        number = match.group(0).split("-", 1)[0]
        if not re.search(rf"^### loc/inbox/(?:done/)?{number}-(?:U-)?review-\S+\.md\s*$", named, re.M):
            issues.append({"line": 0, "format": True, "problem": f"## Review traceability does not name "
                           f"loc/inbox/{path.name}: `### <its path>`, then a line for every finding of it"})
            continue
        review = sections_of(path.read_text(encoding="utf-8", errors="replace"))
        findings = [line for line in review.get("Findings", []) if line.startswith("- ")]
        lines = {}
        for ref, what, rest in traced:
            if not ref.startswith(f"{number} "):
                continue
            if ref in lines:
                issue(f"{ref} is there twice")
            lines[ref] = what
            index = int(ref.split("#")[1])
            if not 1 <= index <= len(findings):
                issue(f"{ref}: the review has no such finding")
            elif what is None:
                issue(f"{ref}: expected `fix → AC-NN`, `enough — <the judge's reason>`, `question — <the answered "
                      "file>` or `out of scope — <why>`")
            elif what == "fix":
                for name in sorted(set(rest.split(", ")) - own):
                    issue(f"{ref}: the plan has no {name}")
            elif what == "enough" and "Judge: fix —" in findings[index - 1]:
                issue(f"{ref}: the judge said `fix`; it is never overruled, only out of scope with its reason")
            elif what == "question":
                asked = find_input(file.group(0)) if (file := INPUT.search(rest)) and file.group(1) == "question" else None
                if not (asked and answered(asked.read_text(encoding="utf-8", errors="replace"))):
                    issue(f"{ref}: no answered question file in `{rest}`")
        resolution = "\n".join(review.get("Resolution", []))
        for index in range(1, len(findings) + 1):
            ref = f"{number} #{index}"
            if ref not in lines and not re.search(rf"\b{re.escape(ref)}(?!\d)", resolution):
                issue(f"{ref} is missing")


BRAINSTORM_DECISION = re.compile(r"^- (~~)?(B-\d{2,})\b", re.M)


def check_brainstorm(text: str, issues: list) -> None:
    """A plan made from a brainstorm names the decisions it covers, so brainstorm_close.py can mark them."""
    source = re.search(r"^\*\*Source:\*\*(.*)$", text, re.MULTILINE)
    for match in INPUT.finditer(source.group(1) if source else ""):
        path = find_input(match.group(0)) if match.group(1) == "brainstorm" else None
        if not path:
            continue
        decisions = "\n".join(sections_of(path.read_text(encoding="utf-8", errors="replace")).get("Decisions", []))
        current = {m.group(2) for m in BRAINSTORM_DECISION.finditer(decisions) if not m.group(1)}
        covered = current & set(re.findall(r"\bB-\d{2,}\b", source.group(1)))
        if current and not current & set(re.findall(r"\bB-\d{2,}\b", text)):
            issues.append({"line": 0, "format": True, "problem": (
                f"the plan names no decision of {match.group(0)}: list those it covers in **Source:** "
                f"(e.g. `{match.group(0)} B-01, B-03`)")})
        own = set(AC_ID.findall("\n".join(sections_of(text).get(ACCEPTANCE, []))))
        for line in sections_of(path.read_text(encoding="utf-8", errors="replace")).get(ACCEPTANCE, []):
            criterion = BRAINSTORM_AC.match(line.strip())
            if (criterion and criterion.group("id") not in own
                    and covered & set(re.findall(r"\bB-\d{2,}\b", criterion.group("refs")))):
                issues.append({"line": 0, "problem": (
                    f"{criterion.group('id')} of {match.group(0)} belongs to a decision this plan covers: copy it "
                    f"into ## Acceptance criteria with the same number ('{line.strip()}')")})


AC_ID = re.compile(r"^- (AC-\d{2,})", re.M)
BRAINSTORM_AC = re.compile(r"^- (?P<id>AC-\d{2,}) \((?P<refs>[^)]*)\):")
REPLANNED = re.compile(r"^\*\*Replanned:\*\*\s*(\d{3,})", re.M)
APPROVED = re.compile(r"^\*\*Approved by user:\*\*\s*\S", re.M)


def check_stuck(text: str, issues: list) -> None:
    """One new plan per stuck file: a second needs the user's words, or the work goes in circles."""
    if APPROVED.search(text):
        return
    source = re.search(r"^\*\*Source:\*\*(.*)$", text, re.MULTILINE)
    own = re.match(r"#\s*(\d{3,})", text)
    for match in INPUT.finditer(source.group(1) if source else ""):
        path = find_input(match.group(0)) if match.group(1) == "stuck" else None
        stuck = path.read_text(encoding="utf-8", errors="replace") if path else ""
        replanned = None if APPROVED.search(stuck) else REPLANNED.search(stuck)  # `stuck_list.py --approve`
        if replanned and not (own and replanned.group(1) == own.group(1)):
            issues.append({"line": 0, "problem": (
                f"{match.group(0)} was already replanned as plan {replanned.group(1)}: a second plan from it "
                "needs the user's consent, `**Approved by user:** <date> — <their words>` (loc-director's stuck list)")})


DECISION = re.compile(r"\bD-\d{2,}\b")


def check_decisions(text: str, issues: list, drafts: bool = True) -> None:
    """A cited decision is in the PRD or planning draft, or an answered question accepts it.

    A question's filename alone is no answer: while its Resolution is empty, dependent work is blocked.
    """
    try:
        prd = (project_dir() / "loc" / "PRD.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        prd = ""
    fragment = "\n".join(sections_of(text).get("PRD fragment", []))
    known = set(DECISION.findall(prd)) | set(DECISION.findall(fragment))
    source = re.search(r"^\*\*Source:\*\*(.*)$", text, re.MULTILINE)
    for number in re.findall(r"(?<![\w-])(\d{3,})-", source.group(1)) if source and drafts else []:
        draft = project_dir() / "loc" / "state" / f"draft-{number}" / "PRD.draft.md"
        if draft.is_file():
            known |= set(DECISION.findall(draft.read_text(encoding="utf-8", errors="replace")))
    new = sorted(set(DECISION.findall(text)) - known)
    if not new:
        return
    proposed = set(new)
    supported, blocked, reported = set(), set(), set()
    for line in text.splitlines():
        decisions = proposed & set(DECISION.findall(line))
        if not decisions:
            continue
        questions = [match for match in INPUT.finditer(line) if match.group(1) == "question"]
        if not questions:
            continue
        unresolved = False
        for match in questions:
            path = find_input(match.group(0))
            body = path.read_text(encoding="utf-8", errors="replace") if path else ""
            if not path or not answered(body):
                name = path.name if path else match.group(0)
                if name not in reported:
                    issues.append({"line": 0, "problem": f"{name} has no answered ## Resolution: dependent work "
                                   "stays blocked; answer it and resume loc-planning explicitly"})
                    reported.add(name)
                unresolved = True
        (blocked if unresolved else supported).update(decisions)
    unsupported = sorted(proposed - supported - blocked)
    if unsupported:
        issues.append({"line": 0, "problem": f"{', '.join(unsupported)} not in loc/PRD.md ## Decisions: a decision "
                       "that follows from the input goes into the draft of loc/PRD.md (scripts/frame_draft.py, "
                       "references/prd.md); one the user never accepted stays out of the plan"})


def check(text: str) -> dict:
    issues = []
    sections = set()
    defended = 0
    section = None
    milestones = 0
    in_fence = False
    milestone, performer = None, None
    tested = {}
    lines = text.splitlines()
    acceptance, reading = None, False
    for number, line in enumerate(lines, 1):  # the criteria first: a proof may name one
        if line.startswith("## "):
            reading = line[3:].strip() == ACCEPTANCE
            if reading:
                acceptance = []
        elif reading:
            acceptance.append((number, line))
    if acceptance is not None:
        check_acceptance(acceptance, issues)

    def close_milestone():
        if milestone:
            check_milestone(milestone, performer, issues, tested)

    roots = plugin_roots()
    for number, line in enumerate(lines, 1):
        if section not in HISTORY:
            for problem in plugin_path_problems(line, roots):
                issues.append({"line": number, "problem": problem})
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if line.startswith("## "):
            close_milestone()
            milestone, performer = None, None
            section = line[3:].strip()
            sections.add(section)
            continue
        if section in HISTORY:
            continue
        if section == DEFENCE and line.startswith("- "):
            defended += 1
        if section == "Milestones" and line.startswith("### "):
            close_milestone()
            milestones += 1
            milestone, performer = f"M{milestones}", None
            tested = {"criteria": None, "no_tests": None}
        elif milestone and CRITERIA.match(line):
            tested["criteria"] = number
        elif milestone and NO_TESTS.match(line):
            tested["no_tests"] = (number, NO_TESTS.match(line).group("reason"))
        elif milestone and MANUAL_CHECK.match(line):
            tested["manual"] = number
        elif milestone and KIND.match(line):
            tested["kind"] = (number, KIND.match(line).group("value"))
        elif milestone and SEARCH_FIELD.match(line):
            field = SEARCH_FIELD.match(line)
            tested.setdefault("fields", {})[field.group("key")] = (number, field.group("value"))
        elif milestone and PERFORMER.match(line):
            performer = (number, PERFORMER.match(line).group("value"))
        if PROOF.match(line):
            if milestone:
                tested.setdefault("proofs", []).append((number, line))

        prose = CODE.sub("", line)
        for match in PHRASE.finditer(prose):
            issues.append({"line": number, "problem": f"undecided phrase: {match.group(0)!r}"})
        for match in PLACEHOLDER.finditer(prose):
            issues.append({"line": number, "problem": f"unfilled placeholder: {match.group(0)}"})

    close_milestone()
    for name in REQUIRED:
        if name not in sections:  # a plan of an older format gets **Status:** needs rework from migrate.py
            issues.append({"line": 0, "problem": f"missing section: ## {name}", **({"format": True} if name == ACCEPTANCE else {})})
    if DEFENCE in sections and defended == 0:
        issues.append({"line": 0, "problem": f"empty section: ## {DEFENCE} (write `- none` when nothing)"})
    if milestones == 0:
        issues.append({"line": 0, "problem": "no milestones (### headings under ## Milestones)"})
    return {"ok": not issues, "milestones": milestones, "issues": issues}


def own_issues(path: Path) -> list:
    """The `--ready` problems of the plan itself, format rules added since left out."""
    text = path.read_text(encoding="utf-8", errors="replace")
    result = check(text)
    check_review(text, result["issues"])
    check_traceability(text, result["issues"])
    check_decisions(text, result["issues"], drafts=False)
    check_ready(text, result["issues"])
    return [issue["problem"] for issue in result["issues"] if not issue.get("format")]


NAME = re.compile(r"^\d{3,}-plan-(\d+)-(easy|medium|hard)-[a-z0-9][a-z0-9-]*\.md$")


LIMITS = {"easy": 24, "medium": 16, "hard": 12}


def source_numbers(text: str) -> set:
    source = re.search(r"^\*\*Source:\*\*(.*)$", text, re.MULTILINE)
    return {match.group(0).split("-", 1)[0] for match in INPUT.finditer(source.group(1) if source else "")}


def check_join(plan: Path, text: str, result: dict) -> None:
    """A `join` note, never an issue: another open plan comes from the same input, so the two may be one."""
    numbers = source_numbers(text)
    for other in sorted((project_dir() / "loc" / "inbox").glob("*-plan-*.md")):
        if other.name == plan.name:
            continue
        shared = numbers & source_numbers(other.read_text(encoding="utf-8", errors="replace"))
        if shared:
            result.setdefault("notes", []).append({
                "note": "join", "plan": other.name, "source": sorted(shared),
                "message": f"{other.name} comes from the same input ({', '.join(sorted(shared))}): "
                           "one input goes to one plan, so add this work to it unless its limit or an order "
                           "between them forbids (loc-planning step 5)"})


def check_name(name: str, result: dict) -> None:
    """The name gives the group and the difficulty, and the plan keeps to its milestone limit."""
    issues = result["issues"]
    match = NAME.match(name)
    if match:
        limit = LIMITS[match.group(2)]
        count = result["milestones"]
        if count > limit:
            issues.append({"line": 0, "problem": f"{match.group(2)} plan with {count} milestones, the limit is "
                           f"{limit}: split it into several plans (loc-planning step 5)"})
    else:
        issues.append({"line": 0, "problem": f"file name {name}: expected NNN-plan-<group>-<easy|medium|hard>-<topic>.md "
                       "(loc-planning step 5); rename it with mv"})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("plan", type=Path, help="plan file, e.g. loc/inbox/007-plan-csv-export.md")
    parser.add_argument("--ready", action="store_true",
                        help="before execution: also require a recorded gate and a closed input file")
    args = parser.parse_args()
    try:
        text = args.plan.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        print(json.dumps({"plan": args.plan.as_posix(), "ok": False, "error": str(error)}))
        return 2
    result = check(text)
    check_review(text, result["issues"])
    check_traceability(text, result["issues"])
    check_decisions(text, result["issues"], drafts=not args.ready)
    check_brainstorm(text, result["issues"])
    check_stuck(text, result["issues"])
    check_join(args.plan, text, result)
    if not args.ready:
        check_name(args.plan.name, result)
    result["ok"] = not result["issues"]
    if args.ready:
        # A plan that passed its gate is not failed by a format rule added since: it still runs.
        result["issues"] = [issue for issue in result["issues"] if not issue.pop("format", False)]
        check_ready(text, result["issues"])
        gaps = frame.missing(project_dir())
        if gaps:  # no goal, no work: never filtered as format
            result["issues"].append({"line": 0, "problem": "project frame missing: " + ", ".join(gaps)
                                     + " (repair it: ${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/frame.md)"})
        result["ok"] = not result["issues"]
    print(json.dumps({"plan": args.plan.as_posix(), **result}, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
