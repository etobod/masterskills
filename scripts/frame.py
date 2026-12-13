#!/usr/bin/env python3
"""Check the project's frame: no goal, no work.

The frame is what every plan and review is weighed against:
  - `loc/PRD.md` `## Goal`, `## Core idea` and `## Scenarios`, each with more than the
    template's comments and placeholders (a missing heading counts as empty);
  - a test command in `CLAUDE.md` `## Commands` (a line naming `test` or `spec`) and a
    `Fast tests:` line (a command, or `none yet` before the project has a suite);
  - `CLAUDE.md` `## Invariants`, `## Limits` and `## User language`, which the judge,
    the architect and the critics weigh by (a missing heading counts as empty, an
    explicit `- none` as filled);
  - `loc/` in the current format (`scripts/migrate.py` `FORMAT`).

Prints JSON `{"ok": bool, "missing": ["loc/PRD.md ## Goal", ...]}` and exits 1 when
something is missing; `"rework": ["012", ...]` lists open plans the format
migration marked `needs rework` (they do not make the frame fail). The repair is asked in the main session, one blocking question
naming each step (`skills/loc-init/references/frame.md`); nothing is filled without the user.

Usage: frame.py [--project <dir>]
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from init_project import PRD_FRAME, empty_sections  # noqa: E402
from migrate import FORMAT, read_format  # noqa: E402

# The CLAUDE.md sections every judge, architect and critic weighs a change by.
WEIGHED = ["Invariants", "Limits", "User language"]

COMMENT = re.compile(r"<!--.*?-->", re.S)
TEST_NAME = re.compile(r"test|spec", re.I)
COMMANDS = re.compile(r"(?ms)^## Commands\s*?$(.*?)(?=^## |\Z)")


FAST = re.compile(r"^\W*Fast tests:\W*(?P<command>.*?)[\s`]*$", re.I)


def commands(project: Path) -> list:
    """The lines of `CLAUDE.md` `## Commands`, comments left out."""
    try:
        text = (project / "CLAUDE.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    section = COMMANDS.search(text)
    return COMMENT.sub("", section.group(1)).splitlines() if section else []


def has_test_command(project: Path) -> bool:
    """`CLAUDE.md` `## Commands` names a command that runs the tests."""
    return any(TEST_NAME.search(line) for line in commands(project))


def fast_tests(project: Path):
    """The command of the `Fast tests:` line of `CLAUDE.md` `## Commands`, the project's quick
    existing tests every code milestone's proof runs; None without the line or with `none yet`."""
    for line in commands(project):
        match = FAST.match(line)
        if match:
            command = match.group("command").strip("` ")
            return None if not command or command.lower().startswith("none") else command
    return None


def missing(project: Path) -> list:
    prd = project / "loc" / "PRD.md"
    if prd.is_file():
        gaps = [f"loc/PRD.md ## {name}" for name in empty_sections(prd, PRD_FRAME, missing_is_empty=True)]
    else:
        gaps = [f"loc/PRD.md ## {name}" for name in PRD_FRAME]
    if not has_test_command(project):
        gaps.append("CLAUDE.md ## Commands: test command")
    if not any(FAST.match(line) for line in commands(project)):
        gaps.append("CLAUDE.md ## Commands: Fast tests line")
    claude = project / "CLAUDE.md"
    empty = empty_sections(claude, WEIGHED, missing_is_empty=True) if claude.is_file() else WEIGHED
    gaps += [f"CLAUDE.md ## {name}" for name in empty]
    version = read_format(project / "loc")
    if version is not None and version < FORMAT:
        gaps.append(f"loc/ format {version}: migrate to format {FORMAT}")
    return gaps


REWORK = re.compile(r"(?m)^\*\*Status:\*\*\s*needs rework")


def rework(project: Path) -> list:
    """Open plans the format migration marked `needs rework`: each goes to loc-planning <NNN> before a run."""
    inbox = project / "loc" / "inbox"
    return sorted(path.name[:3] for path in inbox.glob("[0-9][0-9][0-9]-*plan-*.md")
                  if REWORK.search(path.read_text(encoding="utf-8", errors="replace"))) if inbox.is_dir() else []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path,
                        default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    args = parser.parse_args()
    gaps = missing(args.project)
    report = {"ok": not gaps, "missing": gaps}
    plans = rework(args.project)
    if plans:
        report["rework"] = plans
    print(json.dumps(report, indent=2))
    return 0 if not gaps else 1


if __name__ == "__main__":
    sys.exit(main())
