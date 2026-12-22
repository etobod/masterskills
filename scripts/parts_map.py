#!/usr/bin/env python3
"""The parts map of `loc/TEST-PLAN.md`: which test file covers which part of the product.

Section `## (f) Parts map` holds a table, one row per part (a top-level module or a
step of a `loc/PRD.md` scenario) with its one test file, the scenarios it serves and
the project `qa-*` skills it leaves to; an `e2e: <what changed>` row holds the e2e
test of one change a plan made (rows of older runs say `e2e: scenario <n>`). Below the table, `Unmapped:` lists the suite's test files no row
names yet: `none` when every file is mapped, `none yet (no test suite)` before there
is a suite. `loc-qa` writes the rows at a plan's end; this script reads them and
keeps the `Unmapped:` line up to date (`add_unmapped`, run by the format 6 -> 7 migration
and by `init_project.py`), and never changes a row or a test file.

Usage: parts_map.py [--project <dir>]
Prints JSON {"present", "rows", "unmapped", "files", "new"}: `files` are the suite's
test files, `new` those neither mapped nor listed as unmapped.
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path

TEST_PLAN = "loc/TEST-PLAN.md"
TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "loc" / "TEST-PLAN.md"
SECTION = re.compile(r"(?ms)^## \(f\)[^\n]*\n(.*?)(?=^## |\Z)")
COMMENT = re.compile(r"<!--.*?-->", re.S)
UNMAPPED = re.compile(r"(?m)^Unmapped:[ \t]*(.*?)[ \t]*$")
TOKEN = re.compile(r"`([^`]+)`")
NAMES = ("test_*", "*_test.*", "*.test.*", "*.spec.*")
SKIP = {".git", "node_modules", "loc", "__pycache__", ".venv", "venv"}
NO_SUITE = "none yet (no test suite)"


def parse(text: str) -> dict:
    """{"present": bool, "rows": [{"part", "files", "scenarios"}], "unmapped": [...] or None}.
    `present` is false without section (f); `unmapped` is None without its line."""
    section = SECTION.search(text.replace("\r\n", "\n"))
    if not section:
        return {"present": False, "rows": [], "unmapped": None}
    body = COMMENT.sub("", section.group(1))
    rows = []
    for line in body.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        row = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(row) < 3 or row[0].lower() == "part" or not row[0].strip("-: "):
            continue
        rows.append({"part": row[0], "files": TOKEN.findall(row[1]), "scenarios": row[2]})
    match = UNMAPPED.search(body)
    return {"present": True, "rows": rows, "unmapped": None if not match else TOKEN.findall(match.group(1))}


def read(project: Path) -> dict:
    path = project / TEST_PLAN
    return parse(path.read_text(encoding="utf-8", errors="replace") if path.is_file() else "")


def listed(project: Path) -> list:
    """Files git sees in the project (tracked, or untracked and not ignored); without git, a walk."""
    try:
        if not (project / ".git").exists():
            raise OSError("not a git repository root")
        out = subprocess.run(["git", "-c", "core.quotePath=false", "-C", str(project), "ls-files", "-co", "--exclude-standard"],
                             capture_output=True, text=True, encoding="utf-8", check=True).stdout
        return [line for line in out.splitlines() if line]
    except (OSError, subprocess.CalledProcessError):
        found = []
        for root, dirs, files in os.walk(project):
            dirs[:] = [d for d in dirs if d not in SKIP]
            found += [Path(root, name).relative_to(project).as_posix() for name in files]
        return found


def test_files(project: Path) -> list:
    """The suite's test files, found by name (`test_*`, `*_test.*`, `*.test.*`, `*.spec.*`), outside `loc/`."""
    return sorted(path for path in listed(project)
                  if not set(path.split("/")[:-1]) & SKIP
                  and any(fnmatch.fnmatch(path.rsplit("/", 1)[-1], name) for name in NAMES))


def mapped(data: dict) -> set:
    return {file for row in data["rows"] for file in row["files"]}


def new_files(project: Path, data: dict) -> list:
    known = mapped(data) | set(data["unmapped"] or [])
    return [file for file in test_files(project) if file not in known]


def add_unmapped(project: Path) -> list:
    """Add section (f) from the template when `loc/TEST-PLAN.md` lacks it, and each test file
    no row names to its `Unmapped:` line; return the files added."""
    path = project / TEST_PLAN
    if not path.is_file():
        return []
    raw = path.read_bytes().decode("utf-8", errors="surrogateescape")
    nl = "\r\n" if "\r\n" in raw else "\n"
    text = raw.replace("\r\n", "\n")
    if not SECTION.search(text):
        block = SECTION.search(TEMPLATE.read_text(encoding="utf-8")).group(0).rstrip("\n")
        text = text.rstrip("\n") + "\n\n" + block + "\n"
    data = parse(text)
    new = new_files(project, data)
    names = (data["unmapped"] or []) + new
    value = ", ".join(f"`{name}`" for name in names) if names else ("none" if data["rows"] else NO_SUITE)
    section = SECTION.search(text)
    body = section.group(1)
    match = UNMAPPED.search(body)
    if match and match.group(1) == value and text == raw.replace("\r\n", "\n"):
        return []
    if match:
        body = body[:match.start(1)] + value + body[match.end(1):]
    else:
        body = body.rstrip("\n") + f"\n\nUnmapped: {value}\n\n"
    text = text[:section.start(1)] + body + text[section.end(1):]
    path.write_bytes(text.replace("\n", nl).encode("utf-8", errors="surrogateescape"))
    return new


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    args = parser.parse_args()
    data = read(args.project)
    print(json.dumps({**data, "files": test_files(args.project), "new": new_files(args.project, data)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
