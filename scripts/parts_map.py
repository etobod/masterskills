#!/usr/bin/env python3
"""The parts map of `loc/TEST-PLAN.md`: which test file covers which part of the product.

Section `## (f) Parts map` holds a table, one row per part (a top-level module or a
step of a `loc/PRD.md` scenario) with its one test file, the scenarios it serves and
the project `qa-*` skills it leaves to; an `e2e: <what changed>` row holds the e2e
test of one change a plan made (rows of older runs say `e2e: scenario <n>`). Below the table, `Unmapped:` lists the suite's test files no row
names yet: `none` when every file is mapped, `none yet (no test suite)` before there
is a suite. `loc-qa` writes the rows at a plan's end; this script reads them and
keeps the `Unmapped:` line up to date (`update_unmapped`, run by the format 6 -> 7 migration
and by `init_project.py`), and never changes a row or a test file.

Product code may be named like a test (`test_copies.py`): a file the part of a row names, and
no row has as its test, is product code, not one of the suite's files.

Usage: parts_map.py [--project <dir>] [--check]
Prints JSON {"present", "rows", "unmapped", "files", "new"}: `files` are the suite's
test files, `new` those neither mapped nor listed as unmapped. `--check` is for a map meant
to be complete: it adds "ok", `stale` (named, but not there), `duplicates` (a part or a file
twice) and `owners` (a part without exactly one test file, or a test file that is a part),
and exits 1 unless the section is there and every one of these lists, `new` and `unmapped` is empty.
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


def parts_named(data: dict) -> set:
    """The paths in backticks that the parts of the rows name."""
    return {name for row in data["rows"] for name in TOKEN.findall(row["part"])}


def suite(project: Path, data: dict) -> list:
    """The test files of the project, without product code named like a test."""
    product = parts_named(data) - mapped(data)
    return [file for file in test_files(project) if file not in product]


def new_files(project: Path, data: dict) -> list:
    known = mapped(data) | set(data["unmapped"] or [])
    return [file for file in suite(project, data) if file not in known]


def there(project: Path, name: str) -> bool:
    """Whether a named test file exists; a map may also name a directory or a pattern."""
    if (project / name).exists():
        return True
    try:
        return "*" in name and next(project.glob(name), None) is not None
    except (NotImplementedError, ValueError):  # an absolute or a broken pattern
        return False


def stale_rows(project: Path, data: dict) -> list:
    return sorted(name for name in mapped(data) if not there(project, name))


def stale_unmapped(project: Path, data: dict) -> list:
    return sorted({name for name in data["unmapped"] or [] if not there(project, name)})


def duplicates(data: dict) -> list:
    """Each part with two rows and each file under two parts."""
    problems, seen_parts, seen_files = [], set(), {}
    for row in data["rows"]:
        if row["part"] in seen_parts:
            problems.append(f"part {row['part']} twice")
        seen_parts.add(row["part"])
        for file in row["files"]:
            if file in seen_files:
                problems.append(f"{file} covers both {seen_files[file]} and {row['part']}")
            seen_files[file] = row["part"]
    return problems


def owners(data: dict) -> list:
    """Each part without exactly one test file."""
    return [f"part {row['part']} has {len(row['files'])} test files, not one" for row in data["rows"] if len(row["files"]) != 1]


def defects(project: Path, data: dict) -> dict:
    """What keeps the map from being complete; every list is empty in a complete one."""
    unmapped, rows = data["unmapped"] or [], mapped(data)
    twice = sorted({name for name in unmapped if unmapped.count(name) > 1})
    return {"new": new_files(project, data),
            "stale": sorted({*stale_rows(project, data), *stale_unmapped(project, data)}),
            "duplicates": duplicates(data) + [f"{name} is mapped and unmapped" for name in sorted(rows & set(unmapped))]
            + [f"{name} is unmapped twice" for name in twice],
            "owners": owners(data) + [f"{name} is a part and a test file" for name in sorted(parts_named(data) & rows)],
            "unmapped": unmapped}


def add_unmapped(project: Path) -> list:
    """The files `update_unmapped` added."""
    return update_unmapped(project)[0]


def update_unmapped(project: Path) -> tuple:
    """Add section (f) from the template when `loc/TEST-PLAN.md` lacks it, and make its `Unmapped:`
    line name each test file no row names, once, and nothing else; return the files added and taken off."""
    path = project / TEST_PLAN
    if not path.is_file():
        return [], []
    raw = path.read_bytes().decode("utf-8", errors="surrogateescape")
    nl = "\r\n" if "\r\n" in raw else "\n"
    text = raw.replace("\r\n", "\n")
    if not SECTION.search(text):
        block = SECTION.search(TEMPLATE.read_text(encoding="utf-8")).group(0).rstrip("\n")
        text = text.rstrip("\n") + "\n\n" + block + "\n"
    data = parse(text)
    new = new_files(project, data)
    gone = {*stale_unmapped(project, data), *mapped(data), *parts_named(data)}
    kept = [name for name in dict.fromkeys(data["unmapped"] or []) if name not in gone]
    dropped = [name for name in dict.fromkeys(data["unmapped"] or []) if name in gone]
    names = kept + new
    value = ", ".join(f"`{name}`" for name in names) if names else ("none" if data["rows"] else NO_SUITE)
    section = SECTION.search(text)
    body = section.group(1)
    match = UNMAPPED.search(body)
    if match and match.group(1) == value and text == raw.replace("\r\n", "\n"):
        return [], []
    if match:
        body = body[:match.start(1)] + value + body[match.end(1):]
    else:
        body = body.rstrip("\n") + f"\n\nUnmapped: {value}\n\n"
    text = text[:section.start(1)] + body + text[section.end(1):]
    path.write_bytes(text.replace("\n", nl).encode("utf-8", errors="surrogateescape"))
    return new, dropped


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    parser.add_argument("--check", action="store_true", help="exit 1 unless the map is complete and right")
    args = parser.parse_args()
    data = read(args.project)
    result = {**data, "files": suite(args.project, data), "new": new_files(args.project, data)}
    if args.check:
        found = defects(args.project, data)
        result = {"ok": data["present"] and not any(found.values()), **result, **found}
    print(json.dumps(result, indent=2))
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
