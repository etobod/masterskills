#!/usr/bin/env python3
"""The acceptance criteria of `loc/` format 8: everything the plugin needs to work in a project.

Each item (P7-01 ... P7-14 from format 7, P8-01 from format 8) is checked against the files as they are now and says who fixes
it when it fails: `script` (the format 7 migration and `init_project.py` do it),
`loc-init asking` (drafted and asked in one question, `skills/loc-init/references/frame.md`),
`user` or `loc-qa` (a plan's QA step). `skills/loc-init/references/format.md` lists the
same items for people. An early form counts as met: an empty parts map in a project with no
test suite yet.

`migrate.py` writes `loc/VERSION` 7 or 8 only when every item of that format passes (`--migrating` leaves out the
version itself from P7-01); `init_project.py` reports the result after setting a project up.

Usage: format_check.py [--project <dir>] [--migrating] [--list]
Prints JSON {"ok": bool, "items": [{"id", "text", "ok", "problem", "fix", "by"}]} and exits 1
when an item fails; `--list` prints the items without checking anything.
"""
import argparse
import copy
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import init_project  # noqa: E402
import parts_map  # noqa: E402
import prd_lint  # noqa: E402
from frame import WEIGHED, has_test_command  # noqa: E402
from init_project import (OPENCODE_BAT, OLD_CLAUDE_BAT, LOC_ENTRY, POLISH, PRD_FRAME,  # noqa: E402
                          claude_sections, empty_sections, section_bodies)

VERSION = 8
REVIEW = "loc/state/prd-review.md"
REVIEWED = re.compile(r"(?m)^PRD review: done \d{4}-\d{2}-\d{2}")
DIRS = ["loc/inbox", "loc/inbox/done", "loc/diagrams", "loc/state", "loc/review"]
DOCS = ["loc/PRD.md", "loc/PATTERNS.md", "loc/MEMORY.md", "loc/moves.md"]
PRD_HEADINGS = ["Decisions", "Priorities", "Directions"]
TEST_PLAN_SECTIONS = ["a", "b", "c", "d", "e", "f"]
OPEN_PLAN = re.compile(r"^\d{3,}-plan-.*\.md$")
FINISHED = re.compile(r"(?m)^\*\*Status:\*\*[ \t]*(done|closed|needs rework)\b", re.I)
OLD_CRITERIA = re.compile(r"(?m)^\*\*Criteria:\*\*")
OLD_GATE = re.compile(r"(^|/)(red|code-review)$|^final-review$")
CALL = re.compile(r'(?m)^@call "([^"\r\n]*opencode-install\.bat)"')


def headings(path: Path) -> set:
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    return {match.group(1).strip() for match in re.finditer(r"(?m)^## (.+?)\s*$", text)}


def read(path: Path) -> str:
    return path.read_bytes().decode("utf-8", errors="replace").replace("\r\n", "\n") if path.is_file() else ""


# Each check returns the problem, "" when the item is met.

def structure(project: Path, migrating: bool) -> str:
    missing = [name + "/" for name in DIRS if not (project / name).is_dir()]
    problems = [f"missing {', '.join(missing)}"] if missing else []
    if not migrating:
        version = read(project / "loc" / "VERSION").strip()
        if version != str(VERSION):
            problems.append(f"loc/VERSION is {version or 'missing'}, not {VERSION}")
    return "; ".join(problems)


def prd_frame(project: Path, migrating: bool) -> str:
    prd = project / "loc" / "PRD.md"
    empty = empty_sections(prd, PRD_FRAME, missing_is_empty=True) if prd.is_file() else PRD_FRAME
    return f"empty: {', '.join('## ' + name for name in empty)}" if empty else ""


def prd_headings(project: Path, migrating: bool) -> str:
    missing = [name for name in PRD_HEADINGS if name not in headings(project / "loc" / "PRD.md")]
    return f"loc/PRD.md has no {', '.join('## ' + name for name in missing)}" if missing else ""


def claude_md(project: Path, migrating: bool) -> str:
    path = project / "CLAUDE.md"
    if not path.is_file():
        return "no CLAUDE.md"
    present = {name.lower() for name in headings(path)}
    names = [name for name, _ in claude_sections()]
    missing = [name for name in names if name.lower() not in present]
    bodies = section_bodies(path)
    polish = [name for name in names if POLISH.search(bodies.get(name, ""))]
    problems = [f"no {', '.join('## ' + name for name in missing)}"] if missing else []
    problems += [f"not in English: {', '.join('## ' + name for name in polish)}"] if polish else []
    return "; ".join(problems)


def test_commands(project: Path, migrating: bool) -> str:
    return "" if has_test_command(project) else "## Commands names no test command"


def weighed(project: Path, migrating: bool) -> str:
    path = project / "CLAUDE.md"
    empty = empty_sections(path, WEIGHED, missing_is_empty=True) if path.is_file() else WEIGHED
    return f"empty: {', '.join('## ' + name for name in empty)}" if empty else ""


def overlap(project: Path, migrating: bool) -> str:
    section = re.search(r"(?ms)^## Tests[ \t]*\n(.*?)(?=^## |\Z)", read(project / "CLAUDE.md"))
    return "" if section and init_project.OVERLAP_KEY in section.group(1) else \
        "CLAUDE.md ## Tests lacks the rule that a `qa-*` skill never checks what the plugin's tests cover"


def test_plan(project: Path, migrating: bool) -> str:
    path = project / parts_map.TEST_PLAN
    if not path.is_file():
        return "no loc/TEST-PLAN.md"
    text = read(path)
    missing = [f"({name})" for name in TEST_PLAN_SECTIONS if not re.search(rf"(?m)^## \({name}\)", text)]
    if missing:
        return f"loc/TEST-PLAN.md has no section {', '.join(missing)}"
    data = parts_map.parse(text)
    if data["unmapped"] is None:
        return "the parts map has no `Unmapped:` line"
    new = parts_map.new_files(project, data)
    return f"test files neither mapped nor unmapped: {', '.join(new)}" if new else ""


def parts(project: Path, migrating: bool) -> str:
    data = parts_map.read(project)
    problems, seen_parts, seen_files = [], set(), {}
    for row in data["rows"]:
        if row["part"] in seen_parts:
            problems.append(f"part {row['part']} twice")
        seen_parts.add(row["part"])
        if len(row["files"]) != 1:
            problems.append(f"part {row['part']} has {len(row['files'])} test files, not one")
        for file in row["files"]:
            if file in seen_files:
                problems.append(f"{file} covers both {seen_files[file]} and {row['part']}")
            seen_files[file] = row["part"]
    return "; ".join(problems)


def old_runs(project: Path, migrating: bool) -> str:
    problems = []
    inbox = project / "loc" / "inbox"
    for path in sorted(inbox.glob("*.md")) if inbox.is_dir() else []:
        text = read(path)
        if OPEN_PLAN.match(path.name) and not FINISHED.search(text) and OLD_CRITERIA.search(text):
            problems.append(f"plan {path.name} has a milestone **Criteria:** of the old flow")
    state = project / "loc" / "state"
    for path in sorted(state.glob("*.json")) if state.is_dir() else []:
        if not re.fullmatch(r"\d{3,}\.json", path.name):
            continue
        try:
            data = json.loads(read(path))
        except ValueError:
            continue
        gates = data.get("gates") if isinstance(data, dict) else None
        if data.get("phase") != "done" and isinstance(gates, dict) and any(OLD_GATE.search(key) for key in gates):
            problems.append(f"run {path.name} has gates of the old flow (red, code-review, final-review)")
    return "; ".join(problems)


def launchers(project: Path, migrating: bool) -> str:
    problems = []
    claude = read(project / "claude.bat")
    if claude and OLD_CLAUDE_BAT.match(claude):  # a claude.bat of the user's own is theirs
        problems.append("claude.bat runs `claude`, which in the project is claude.bat itself")
    opencode = read(project / "open-code.bat")
    if opencode:
        expected = init_project.opencode_launcher()
        call = CALL.search(opencode)
        installer = Path(call.group(1)) if call else None
        # Only the masterskills block is loc-init's; the project's own lines around it are theirs.
        if expected and init_project.upgrade_opencode(opencode, expected) != opencode:
            problems.append("open-code.bat does not call this machine's opencode-install.bat")
        elif not installer or init_project.upgrade_opencode(opencode, OPENCODE_BAT.format(installer=installer)) != opencode:
            problems.append("open-code.bat has no masterskills block of the launcher loc-init writes")
        elif not installer.is_file():
            problems.append(f"open-code.bat calls {installer}, which does not exist")
        elif "origin/main" not in read(installer):
            problems.append(f"{installer} does not build origin/main")
    return "; ".join(problems)


def ignore_and_settings(project: Path, migrating: bool) -> str:
    problems = []
    if not any(LOC_ENTRY.match(line.strip()) for line in read(project / ".gitignore").splitlines()):
        problems.append(".gitignore has no loc/ entry")
    path = project / ".claude" / "settings.json"
    template = json.loads((init_project.TEMPLATES / "settings.json").read_text(encoding="utf-8"))
    try:
        settings = json.loads(path.read_bytes().decode("utf-8-sig")) if path.is_file() else None
    except ValueError:
        settings = "invalid"
    if settings is None:
        problems.append("no .claude/settings.json")
    elif not isinstance(settings, dict):
        problems.append(".claude/settings.json is not a valid JSON object")
    else:
        missing = init_project.merge(copy.deepcopy(settings), template)
        if missing:
            problems.append(f".claude/settings.json lacks {', '.join(missing)}")
    return "; ".join(problems)


def docs(project: Path, migrating: bool) -> str:
    missing = [name for name in DOCS if not (project / name).is_file()]
    return f"missing {', '.join(missing)}" if missing else ""


def own_skills(project: Path, migrating: bool) -> str:
    found = init_project.foreign_skills(project)
    return f"not the plugin's: {', '.join(found)}" if found else ""


def fresh(project: Path) -> bool:
    """A PRD with an empty frame and no decision: nothing written yet to review."""
    prd = project / "loc" / "PRD.md"
    if not prd.is_file():
        return True
    text = prd_lint.COMMENT.sub("", read(prd))
    return len(empty_sections(prd, PRD_FRAME, missing_is_empty=True)) == len(PRD_FRAME) and \
        not re.search(r"(?m)^\s*-\s*D-\d+", text)


def prd_review(project: Path, migrating: bool) -> str:
    found = prd_lint.check(project)
    problems = [f"history in {name}, line {', '.join(str(hit['line']) for hit in found if hit['file'] == name)}"
                for name in prd_lint.FILES if any(hit["file"] == name for hit in found)]
    if migrating and not fresh(project) and not REVIEWED.search(read(project / REVIEW)):
        problems.append(f"loc/PRD.md and CLAUDE.md not reviewed for format 8 (no `PRD review: done` in {REVIEW})")
    return "; ".join(problems)


ITEMS = [
    ("P7-01", "loc/ has inbox/, inbox/done/, diagrams/, state/ and review/, and VERSION 8", structure,
     "script", "create the directories; the migration writes VERSION once every other item passes"),
    ("P7-02", "loc/PRD.md ## Goal, ## Core idea and ## Scenarios are filled", prd_frame,
     "loc-init asking", "draft from the project and ask (frame.md)"),
    ("P7-03", "loc/PRD.md has ## Decisions, ## Priorities and ## Directions", prd_headings,
     "script", "add the missing headings before ## Directions"),
    ("P7-04", "CLAUDE.md has every section of the template, written in English", claude_md,
     "script", "add the missing headings; a section not in English is translated by loc-init"),
    ("P7-05", "CLAUDE.md ## Commands has a test command", test_commands,
     "loc-init asking", "draft it (the language's built-in runner without a suite) and ask (frame.md)"),
    ("P7-06", "CLAUDE.md ## Invariants, ## Limits and ## User language are filled", weighed,
     "loc-init asking", "draft from the project and ask (frame.md)"),
    ("P7-07", "CLAUDE.md ## Tests: a project `qa-*` skill never checks what the plugin's part and e2e tests cover",
     overlap, "script", "add the rule line from the template"),
    ("P7-08", "loc/TEST-PLAN.md has sections (a) to (f), and every test file is mapped or listed as unmapped",
     test_plan, "script", "copy the template or add section (f); list each test file no row names as unmapped"),
    ("P7-09", "the parts map has each part once, with one test file, and no file under two parts", parts,
     "loc-qa", "the next plan's QA step merges the duplicates"),
    ("P7-10", "no open plan or unfinished run of the old flow (milestone criteria, red, code-review or "
     "final-review gates)", old_runs, "script", "mark such a plan `needs rework`; keep such a run as NNN.format6.json"),
    ("P7-11", "claude.bat runs claude.exe; open-code.bat is loc-init's launcher and updates from origin/main",
     launchers, "script", "rewrite open-code.bat from this machine's OpenCode build; else rerun "
     "opencode-install.bat, then loc-init"),
    ("P7-12", ".gitignore ignores loc/ and .claude/settings.json has every template value", ignore_and_settings,
     "script", "add the entry and the missing values"),
    ("P7-13", "loc/ has PRD.md, PATTERNS.md, MEMORY.md and moves.md", docs,
     "script", "copy the missing ones from the templates"),
    ("P7-14", "the project has no loc-* skill or command but the plugin's own", own_skills,
     "script", "move each to loc/tmp/, unchanged"),
    ("P8-01", "loc/PRD.md and CLAUDE.md hold only what is current: no decision history, no state between plans, "
     "nothing the code no longer has", prd_review, "loc-init reviewing", "review both files (prd-review.md)"),
]


def check(project: Path, migrating: bool = False, target: int = VERSION) -> dict:
    """Every item of format `target`: the migration to 7 leaves out the items of format 8."""
    items = []
    for item_id, text, function, by, fix in ITEMS:
        if int(item_id[1]) > target:
            continue
        problem = function(project, migrating)
        items.append({"id": item_id, "text": text, "ok": not problem, "problem": problem,
                      "fix": fix if problem else "", "by": by})
    return {"ok": all(item["ok"] for item in items), "items": items}


def failed(result: dict) -> list:
    """`P7-02 (loc-init asking): empty: ## Goal` for each failed item."""
    return [f"{item['id']} ({item['by']}): {item['problem']}" for item in result["items"] if not item["ok"]]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    parser.add_argument("--migrating", action="store_true", help="leave the version out of P7-01")
    parser.add_argument("--list", action="store_true", help="list the items, check nothing")
    args = parser.parse_args()
    if args.list:
        print(json.dumps([{"id": i, "text": t, "by": b} for i, t, _, b, _ in ITEMS], indent=2))
        return 0
    result = check(args.project.resolve(), args.migrating)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
