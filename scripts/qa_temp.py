#!/usr/bin/env python3
"""Remove what loc-qa's own tests left in loc/tmp/ after a run was cut, and nothing else.

    qa_temp.py clean --plan 018 --tests export greet

A test loc-qa writes or changes makes its own directory for each run with its language's
unique-directory call: `loc/tmp/qa-<plan>-<test>-<id>/`, `<id>` of letters, digits and `_`. Its
first file is `.qa-owner` with the line `<plan> <test>`. The test removes the directory itself,
after PASS and after FAIL; this command is run after the tests, for one that was cut or whose
teardown does not work.

It looks only at the direct children of the project's own `loc/tmp/` with exactly such a name
for a test named here. A link, a directory without the marker or with another owner's is never
touched: it goes into `kept` with the reason. The files of an own one are first copied to
`loc/state/<plan>/qa/<directory>/` (a file over 1 MB is only named in `not_kept`, a link is
never followed), then exactly that directory is removed. What cannot be saved is not removed.

It runs no command: the tests themselves are run the project's way, with its permissions.

Prints {"clean": true, "removed": [], "kept": []}. A row of `removed` means that the teardown of
that test does not work: correct it. Exit 1 with `error` when `loc/tmp/` lies outside the project
or something could not be saved or removed, 2 on a bad argument.
"""

import argparse
import json
import os
import re
import shutil
import stat
import sys
from pathlib import Path

MARKER = ".qa-owner"
LIMIT = 1_000_000


def plan_number(value: str) -> str:
    if not re.fullmatch(r"\d{3,}", value):
        raise argparse.ArgumentTypeError(f"{value!r} is not a plan number such as 018")
    return value


def test_name(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_]+(-[A-Za-z0-9_]+)*", value):
        raise argparse.ArgumentTypeError(f"{value!r} is not a test name of letters, digits, '_' and '-'")
    return value


def is_link(path: Path) -> bool:
    """A symbolic link or a Windows junction: its real path is not where it stands."""
    return path.is_symlink() or path.resolve() != path.parent.resolve() / path.name


def foreign(path: Path, owner: str) -> str:
    """Why this directory is not the test's own, or ""."""
    if is_link(path):
        return "a link, not a directory the test made"
    marker = path / MARKER
    if not path.is_dir() or marker.is_symlink() or not marker.is_file():
        return f"no {MARKER}: not made by the test"
    found = marker.read_text(encoding="utf-8", errors="replace").strip()
    return "" if found == owner else f"{MARKER} names another owner: {found[:80]}"


def save(source: Path, target: Path) -> list:
    """Copy the files of `source`, never through a link; the names of those too big to keep."""
    not_kept = []
    for folder, names, files in os.walk(source):
        here = Path(folder)
        names[:] = [name for name in names if not is_link(here / name)]
        for name in files:
            path = here / name
            if is_link(path) or (here == source and name == MARKER):
                continue
            relative = path.relative_to(source)
            if path.stat().st_size > LIMIT:
                not_kept.append(relative.as_posix())
                continue
            (target / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target / relative)
    return not_kept


def writable(function, path, _error) -> None:
    """rmtree's error handler: Windows refuses to delete a read-only file."""
    os.chmod(path, stat.S_IWRITE)
    function(path)


def remove(path: Path) -> None:
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=writable)
    else:
        shutil.rmtree(path, onerror=writable)


def clean(project: Path, plan: str, tests: list) -> dict:
    out = {"clean": True, "removed": [], "kept": []}
    project = project.resolve()
    folder, state = project / "loc" / "tmp", project / "loc" / "state"
    for path in (folder, state):
        if path.exists() and path.resolve() != path:
            return {**out, "clean": False, "error": f"{path.relative_to(project).as_posix()} leads outside its place "
                                                    f"in the project ({path.resolve().as_posix()}): nothing removed"}
    if not folder.is_dir():
        return out
    errors = []
    for test in sorted(set(tests)):
        own = re.compile(rf"qa-{plan}-{re.escape(test)}-[A-Za-z0-9_]+")
        for path in sorted(p for p in folder.iterdir() if own.fullmatch(p.name)):
            rel = path.relative_to(project).as_posix()
            why = foreign(path, f"{plan} {test}")
            if why:
                out["kept"].append({"dir": rel, "why": why})
                continue
            target = state / plan / "qa" / path.name
            try:
                not_kept = save(path, target)
                remove(path)
            except OSError as error:
                errors.append(f"{rel}: {error}")
                out["kept"].append({"dir": rel, "why": "could not be saved or removed"})
                continue
            out["removed"].append({"dir": rel, "test": test, "not_kept": not_kept,
                                   "saved": target.relative_to(project).as_posix() if target.is_dir() else None})
    out["clean"] = not (out["removed"] or out["kept"])
    if errors:
        out["error"] = "; ".join(errors)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("clean", help="save, then remove, what the named tests left in loc/tmp/")
    command.add_argument("--plan", required=True, type=plan_number)
    command.add_argument("--tests", required=True, nargs="+", type=test_name)
    args = parser.parse_args()
    out = clean(Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()), args.plan, args.tests)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 1 if "error" in out else 0


if __name__ == "__main__":
    sys.exit(main())
