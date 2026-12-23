#!/usr/bin/env python3
"""Find history in `loc/PRD.md` and `CLAUDE.md`: lines that say what a decision replaced or extended, or what
holds only until a plan, instead of what holds now.

`loc/PRD.md` holds only what is current: a changed decision is rewritten in full under its own
number, and a state between plans belongs to the plan (`skills/loc-planning/references/prd.md`).
Only references to a decision (`D-NN`) or a plan count, since "replaces" is also an ordinary
word; HTML comments (the template's examples) are left out.

    prd_lint.py [--project <dir>]

Prints JSON {"ok", "hits": [{"file", "line", "text"}]}; exit 1 when a line is found.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

# History forms only: a current decision may still name another one ("reuses the parser of D-02").
HISTORY = re.compile(
    r"\b(replaces|replacing|supersedes|amends)\s+D-\d+"
    r"|\bextends\s+D-\d+\s*:"
    r"|\b(replaced|extended|superseded|amended)\s+by\s+D-\d+"
    r"|\b(partly|partially)\s+(replaced|changed|superseded|dropped|replaces)\b"
    r"|\bformerly\b|→\s*replaced"
    r"|\bthe\s+rest\s+of\s+D-\d+\s+(stays|holds|applies)", re.I)
INTERIM = re.compile(
    r"\b(until|till|before|after)\s+(the\s+)?(plan\s+\d+|(first|second|third|fourth|next|last)\s+plan)\b", re.I)
COMMENT = re.compile(r"<!--.*?-->", re.S)


REVIEW = Path("loc") / "state" / "prd-review.md"
KEPT = re.compile(r"(?m)^Kept:\s*(.+?)\s*$")


def is_kept(line: str, kept: tuple) -> bool:
    """The whole line, then a dash and the reason: the line may hold dashes of its own (`- D-01 — …`)."""
    line = line.strip().removeprefix("- ")
    return any(k.startswith(line) and re.match(r"\s+(?:—|--)\s", k[len(line):])
               for k in (k.removeprefix("- ") for k in kept))


def hits(text: str, kept: tuple = ()) -> list:
    text = COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), text.replace("\r\n", "\n"))
    return [{"line": number, "text": line.strip()}
            for number, line in enumerate(text.split("\n"), 1)
            if (HISTORY.search(line) or INTERIM.search(line)) and not is_kept(line, kept)]


def kept(project: Path) -> tuple:
    """Lines the user chose to keep in loc-init's review: `Kept: <text of the line> — <reason>`."""
    path = project / REVIEW
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    return tuple(KEPT.findall(text.replace("\r\n", "\n")))


FILES = ("loc/PRD.md", "CLAUDE.md")


def check(project: Path) -> list:
    """Hits of both files, each `{"file", "line", "text"}`: both hold only what is current (P8-01)."""
    found = []
    for name in FILES:
        path = project / name
        if path.is_file():
            found += [{"file": name, **hit}
                      for hit in hits(path.read_text(encoding="utf-8", errors="replace"), kept(project))]
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    found = check(parser.parse_args().project.resolve())
    print(json.dumps({"ok": not found, "hits": found}, indent=2, ensure_ascii=False))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
