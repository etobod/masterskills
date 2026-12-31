#!/usr/bin/env python3
"""Record what a plan leaves for later, by the golden rule: one `U` file per plan, or a stuck file.

    leftover.py --plan <plan path> --part errors|old|look --text "<the entry>"
    leftover.py --source "loc-debug: <bug>" --part errors --text "<the entry>"
    leftover.py --plan <plan path> --file loc/inbox/<NNN>-U-user-....md --part errors --text "<the entry>"

Every loop that fixes in rounds (the plan check, the review, loc-qa's tests, loc-debug)
gets 3 rounds alone and 3 with the architect. What is still wrong after that is an
`errors` entry:

- in an open `loc-director` course (`## Course` in `loc/PRD.md`, state open), when the
  plan was not made from a stuck file, it goes to the plan's stuck file: the director
  plans and builds it once more;
- otherwise, and always for `old` (a failing test the plan did not cause, also under
  Errors) and `look` (what only a person can judge), it goes to the plan's one `U` file
  (`NNN-U-user-…`), with the parts Errors and To look at.

A question never comes here: each has its own file (`next_number.py --type question`).

The file of the plan is found by its `**Source:**` naming the plan's file; the first entry
creates it with `next_number.py`, so a second failure never makes a second file. An
entry is one `- ` line: what the problem is, where it is, what to do about it.

Work outside a plan (`loc-debug`) names itself with `--source` in place of `--plan`; its file
is found by that `**Source:**`. `--file` adds the entry to an open `U` file of an earlier plan
instead: the same failure found again stays in one file.

Prints JSON {"file": "loc/inbox/031-U-user-plan-030.md", "part": "errors", "kind": "user",
"created": true}. Exit 1 when the plan file does not exist, 2 on a bad argument.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import course  # noqa: E402

PARTS = {"errors": "## Errors", "old": "## Errors", "look": "## To look at"}
STUCK_PART = "### What remains"
SOURCE = re.compile(r"^\*\*Source:\*\*[ \t]*(.*)$", re.M)
STUCK_NAME = re.compile(r"\d{3,}-(?:U-)?stuck-[^\s`/\\)]+\.md")
USER_NAME = re.compile(r"\d{3,}-(?:U-)?user-")
PLAN_NAME = re.compile(r"^(\d{3,})-plan-(.+)\.md$")
COMMENT = re.compile(r"<!--.*?-->", re.S)
PLACEHOLDER = re.compile(r"^<(?!!--)[^\n]*>$|^\{[A-Z_]+\}$")
SUGGEST = re.compile(r"\bsuggest:\s*([^\n]+)", re.I)
NEXT_NUMBER = Path(__file__).resolve().parent / "next_number.py"


def _section_text(text: str, heading: str) -> str:
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip() == heading), None)
    if start is None:
        return ""
    is_sub = heading.startswith("### ")
    end = next(
        (i for i in range(start + 1, len(lines))
         if lines[i].startswith("## ") or (is_sub and lines[i].startswith("### "))),
        len(lines),
    )
    return "\n".join(lines[start + 1:end])


def _clean_entries(text: str) -> list:
    stripped = COMMENT.sub("", text)
    entries = []
    for raw in stripped.splitlines():
        line = raw.strip()
        if not line:
            continue
        if PLACEHOLDER.match(line):
            continue
        item = line[2:].strip() if line.startswith("- ") else line
        if not item or item.lower() == "none" or PLACEHOLDER.match(item):
            continue
        entries.append(item)
    return entries


def validate_handoff(path: Path) -> list:
    """Validate an active `user` or `stuck` handoff file; historical `done/` files are never re-validated."""
    if path.parent.name == "done":
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        return [f"cannot be read: {error}"]
    problems = []
    source = SOURCE.search(text)
    source_val = COMMENT.sub("", source.group(1)).strip() if source else ""
    if not source_val or PLACEHOLDER.match(source_val):
        problems.append("missing non-empty **Source:**")
    is_stuck = bool(STUCK_NAME.match(path.name))
    if is_stuck:
        entries = _clean_entries(_section_text(text, STUCK_PART))
        has_problem = any(SUGGEST.sub("", e).strip(" -—–;:,.") for e in entries)
        if not has_problem:
            problems.append("missing non-empty ### What remains")
    else:
        entries = _clean_entries(_section_text(text, "## Errors")) + _clean_entries(_section_text(text, "## To look at"))
        has_problem = any(SUGGEST.sub("", e).strip(" -—–;:,.") for e in entries)
        if not has_problem:
            problems.append("missing problem/evidence under ## Errors or ## To look at")
    has_suggest = False
    for entry in entries:
        match = SUGGEST.search(entry)
        if match:
            action = match.group(1).strip()
            if action and action.lower() != "none" and not PLACEHOLDER.match(action):
                has_suggest = True
                break
    if not has_suggest:
        problems.append("missing 'suggest:' with a recommended action")
    return problems


def plan_file(project: Path, plan: str):
    name = Path(plan).name
    for folder in ("inbox", "inbox/done"):
        path = project / "loc" / folder / name
        if path.is_file():
            return path
    return None


def in_course(project: Path) -> bool:
    try:
        text = (project / "loc" / "PRD.md").read_text(encoding="utf-8")
    except OSError:
        return False
    _, section, _ = course.split(text)
    return section is not None and course.is_open(section)


def from_stuck(plan_text: str) -> bool:
    source = SOURCE.search(plan_text)
    return bool(source and STUCK_NAME.search(source.group(1)))


def find(project: Path, kind: str, plan_name: str = "", source_text: str = ""):
    """The open file of a plan (its name in `**Source:**`), or of work outside one (the whole `**Source:**`)."""
    name = USER_NAME if kind == "user" else re.compile(r"\d{3,}-(?:U-)?stuck-")
    for path in sorted((project / "loc" / "inbox").glob("*.md")):
        if not name.match(path.name):
            continue
        source = SOURCE.search(path.read_text(encoding="utf-8", errors="replace"))
        if source and (plan_name in source.group(1) if plan_name else source.group(1).strip() == source_text.strip()):
            return path
    return None


def slug_of(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:50] or "work"


def create(project: Path, kind: str, plan_path: Path = None, source: str = None) -> Path:
    if plan_path is not None:
        match = PLAN_NAME.match(plan_path.name)
        number, topic = (match.group(1), match.group(2)) if match else ("?", plan_path.stem)
        name, slug = f"Plan {number}", f"plan-{number}-{topic}"[:50]
        source = f"loc/inbox/{'done/' if plan_path.parent.name == 'done' else ''}{plan_path.name}"
    else:
        name, slug = source, slug_of(source)
    title = f"{name}: for you" if kind == "user" else f"{name}: left after round 6"
    result = subprocess.run(
        [sys.executable, "-B", str(NEXT_NUMBER), "--project", str(project), "--type", kind,
         "--slug", slug, "--title", title, "--source", source, "--by", "leftover.py"],
        capture_output=True, text=True, encoding="utf-8")
    data = json.loads(result.stdout or "{}")
    if result.returncode != 0 or not data.get("path"):
        raise SystemExit(f"next_number.py failed: {result.stdout}{result.stderr}")
    return project / data["path"]


def add(path: Path, heading: str, entry: str) -> None:
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")
    start = next(i for i, line in enumerate(lines) if line.strip() == heading)
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].startswith("## ") or (heading.startswith("### ") and lines[i].startswith("### "))),
               len(lines))
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1
    lines[end:end] = entry.strip("\n").split("\n")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path,
                        default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    whose = parser.add_mutually_exclusive_group(required=True)
    whose.add_argument("--plan", help="the plan's path, in loc/inbox/ or loc/inbox/done/")
    whose.add_argument("--source", help="work outside a plan, e.g. 'loc-debug: <bug>'")
    parser.add_argument("--file", help="an open U file of an earlier plan that has the same failure")
    parser.add_argument("--part", required=True, choices=sorted(PARTS))
    parser.add_argument("--text", required=True)
    args = parser.parse_args()
    if not args.text.strip():
        parser.error("--text is empty")
    project = args.project.resolve()
    plan_path = None
    if args.plan:
        plan_path = plan_file(project, args.plan)
        if plan_path is None:
            print(json.dumps({"error": f"no plan {args.plan}"}))
            return 1
    if args.file:
        path = project / "loc" / "inbox" / Path(args.file).name
        if not USER_NAME.match(path.name) or not path.is_file():
            print(json.dumps({"error": f"{args.file} is no open user file (U or non-U) in loc/inbox/"}))
            return 1
        stuck, kind, created = False, "user", False
    else:
        stuck = (args.part == "errors" and in_course(project)
                 and not (plan_path and from_stuck(plan_path.read_text(encoding="utf-8", errors="replace"))))
        kind = "stuck" if stuck else "user"
        path = find(project, kind, plan_path.name if plan_path else "", args.source or "")
        created = path is None
        if created:
            path = create(project, kind, plan_path, args.source)
    text = args.text.strip()
    if not text.startswith("- "):
        text = f"- {text}"
    add(path, STUCK_PART if stuck else PARTS[args.part], text)
    print(json.dumps({"file": path.relative_to(project).as_posix(), "part": args.part, "kind": kind,
                      "created": created}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
